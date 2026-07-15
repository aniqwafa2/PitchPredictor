from dataclasses import dataclass

import httpx
from rapidfuzz import fuzz

SPORTSDB_BASE = "https://www.thesportsdb.com/api/v1/json/123"


@dataclass
class SportsDBSearchResult:
    name: str
    team: str | None
    position: str | None
    nationality: str | None
    id_player: str
    confidence: float


class SportsDBClient:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))
        return self._client

    async def search_player(self, name: str) -> list[SportsDBSearchResult]:
        client = await self._ensure_client()
        try:
            r = await client.get(
                f"{SPORTSDB_BASE}/searchplayers.php",
                params={"p": name.strip().replace(" ", "_")},
            )
            r.raise_for_status()
            data = r.json()
        except Exception:
            return []

        raw_players = data.get("player") if isinstance(data, dict) else None
        if not raw_players or not isinstance(raw_players, list):
            return []

        results: list[SportsDBSearchResult] = []
        query_lower = name.lower().strip()
        for p in raw_players:
            pname = p.get("strPlayer", "")
            if not pname:
                continue
            ratio = fuzz.ratio(query_lower, pname.lower()) / 100.0
            results.append(
                SportsDBSearchResult(
                    name=pname,
                    team=p.get("strTeam"),
                    position=p.get("strPosition"),
                    nationality=p.get("strNationality"),
                    id_player=p.get("idPlayer", ""),
                    confidence=round(ratio, 3),
                )
            )

        results.sort(key=lambda x: x.confidence, reverse=True)
        return results

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
