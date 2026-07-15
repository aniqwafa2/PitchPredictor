from dataclasses import dataclass
from typing import Any

from src.data_sync.sportsdb_client import SportsDBClient
from src.data_sync.wikipedia_client import WikipediaClient
from src.database.repository import PlayerRepo
from src.ui.selector import select_from_resolved


@dataclass
class ResolvedPlayer:
    name: str
    team: str | None
    position: str | None
    nationality: str | None
    source: str
    confidence: float


class PlayerResolver:
    def __init__(
        self,
        player_repo: PlayerRepo | None = None,
        sportsdb: SportsDBClient | None = None,
        wikipedia: WikipediaClient | None = None,
    ) -> None:
        self.player_repo = player_repo or PlayerRepo()
        self.sportsdb = sportsdb or SportsDBClient()
        self.wikipedia = wikipedia or WikipediaClient()

    async def resolve(self, name: str) -> ResolvedPlayer | None:
        local_results = self._search_local(name)
        external_results = await self._search_external(name)
        merged = self._merge(local_results, external_results)

        if not merged:
            print(f"No players found matching '{name}'")
            return None

        selected = select_from_resolved(merged)
        return selected

    def _search_local(self, name: str) -> list[dict[str, Any]]:
        return self.player_repo.search_fuzzy(name, threshold=0.4)

    async def _search_external(self, name: str) -> list[ResolvedPlayer]:
        results: list[ResolvedPlayer] = []

        try:
            sportsdb_results = await self.sportsdb.search_player(name)
            for r in sportsdb_results:
                results.append(
                    ResolvedPlayer(
                        name=r.name,
                        team=r.team,
                        position=r.position,
                        nationality=r.nationality,
                        source="sportsdb",
                        confidence=r.confidence,
                    )
                )
        except Exception:
            pass

        try:
            wiki_results = await self.wikipedia.search_player(name)
            for r in wiki_results:
                results.append(
                    ResolvedPlayer(
                        name=r.title,
                        team=r.team,
                        position=r.position,
                        nationality=r.nationality,
                        source="wikipedia",
                        confidence=r.confidence,
                    )
                )
        except Exception:
            pass

        return results

    def _merge(
        self,
        local: list[dict[str, Any]],
        external: list[ResolvedPlayer],
    ) -> list[ResolvedPlayer]:
        seen: dict[str, ResolvedPlayer] = {}

        for p in local:
            key = self._normalize_key(p["name"])
            confidence: float = p.get("confidence", 0.0)
            seen[key] = ResolvedPlayer(
                name=p["name"],
                team=p.get("team"),
                position=p.get("position"),
                nationality=p.get("nationality"),
                source="local",
                confidence=confidence,
            )

        for p in external:
            key = self._normalize_key(p.name)
            if key not in seen or p.confidence > seen[key].confidence:
                seen[key] = p

        merged = list(seen.values())
        merged.sort(key=lambda x: x.confidence, reverse=True)
        return merged

    @staticmethod
    def _normalize_key(name: str) -> str:
        return name.lower().strip()

    async def close(self) -> None:
        await self.sportsdb.close()
        await self.wikipedia.close()


def format_player_label(player: ResolvedPlayer) -> str:
    team_str = player.team or "No team"
    pos_str = player.position or "?"
    return f"{player.name} ({team_str}, {pos_str})"
