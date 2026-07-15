import html
import re
from dataclasses import dataclass
from typing import Any

import httpx

WIKI_API = "https://en.wikipedia.org/w/api.php"

POSITION_KEYWORDS: dict[str, str] = {
    "forward": "Forward",
    "striker": "Forward",
    "goalkeeper": "Goalkeeper",
    "centre-back": "Defender",
    "center-back": "Defender",
    "centre back": "Defender",
    "center back": "Defender",
    "right-back": "Defender",
    "right back": "Defender",
    "left-back": "Defender",
    "left back": "Defender",
    "full-back": "Defender",
    "full back": "Defender",
    "defender": "Defender",
    "midfielder": "Midfielder",
    "winger": "Midfielder",
    "attacking midfielder": "Midfielder",
    "central midfielder": "Midfielder",
    "defensive midfielder": "Midfielder",
}


@dataclass
class WikipediaSearchResult:
    title: str
    page_id: int
    position: str | None
    team: str | None
    nationality: str | None
    snippet: str
    confidence: float


class WikipediaClient:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(10.0))
        return self._client

    async def search_player(self, name: str) -> list[WikipediaSearchResult]:
        client = await self._ensure_client()
        try:
            r = await client.get(
                WIKI_API,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": f"{name} footballer",
                    "srlimit": 10,
                    "format": "json",
                },
            )
            r.raise_for_status()
            data = r.json()
        except Exception:
            return []

        search_results: list[dict[str, Any]] = (
            data.get("query", {}).get("search", []) if isinstance(data, dict) else []
        )
        if not search_results:
            return []

        results: list[WikipediaSearchResult] = []
        query_lower = name.lower().strip()

        for item in search_results:
            title: str = item.get("title", "")
            snippet_raw: str = item.get("snippet", "")
            wordcount: int = item.get("wordcount", 0)

            if not title or not self._is_player_article(title, snippet_raw, wordcount):
                continue

            snippet = re.sub(r"<[^>]+>", "", snippet_raw)
            snippet = html.unescape(snippet)

            from rapidfuzz import fuzz

            ratio = fuzz.ratio(query_lower, title.lower()) / 100.0
            nationality, position, team = self._parse_snippet(snippet)

            results.append(
                WikipediaSearchResult(
                    title=title,
                    page_id=item.get("pageid", 0),
                    position=position,
                    team=team,
                    nationality=nationality,
                    snippet=snippet,
                    confidence=round(ratio, 3),
                )
            )

        results.sort(key=lambda x: x.confidence, reverse=True)
        return results

    @staticmethod
    def _is_player_article(title: str, snippet: str, wordcount: int) -> bool:
        lower_title = title.lower()
        if "disambiguation" in lower_title:
            return False
        if lower_title.startswith("list of"):
            return False
        if "rivalry" in lower_title:
            return False
        if wordcount < 50:
            return False

        lower_snippet = snippet.lower()
        if (
            "footballer" not in lower_snippet
            and "football player" not in lower_snippet
            and "soccer player" not in lower_snippet
        ):
            return False

        return True

    @staticmethod
    def _parse_snippet(snippet: str) -> tuple[str | None, str | None, str | None]:
        nationality: str | None = None
        position: str | None = None
        team: str | None = None

        nat_match = re.search(r"(\w{3,})\s+(?:\w+\s+)?(?:professional|former)\s+football", snippet)
        if nat_match:
            nationality = nat_match.group(1)

        pos_match = re.search(r"plays as (?:a |an )?([\w-]+)", snippet)
        if pos_match:
            raw = pos_match.group(1).strip()
            position = POSITION_KEYWORDS.get(raw.lower(), raw.capitalize())

        if not team:
            tm = re.search(r"\w+ (?:club|squad|team) ([\w\s'&-]+?)(?:[,.]| and| \|| \w)", snippet)
            if tm:
                team = tm.group(1).strip()
        if not team:
            tm = re.search(
                r"plays as (?:a |an )?[\w-]+ for ([\w\s'&-]+?)(?:[,.]| and| \||$)", snippet
            )
            if tm:
                team = tm.group(1).strip()
        if not team:
            tm = re.search(r"(?:plays for|plays at) ([\w\s'&-]+?)(?:[,.]| and| \||$)", snippet)
            if tm:
                team = tm.group(1).strip()

        return nationality, position, team

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
