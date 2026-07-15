import re
from dataclasses import dataclass, field

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.core.exceptions import ApiConnectionError, ApiError, ApiRateLimitError

_PESDB_RETRY = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((ApiConnectionError, ApiRateLimitError)),
    reraise=True,
)


@dataclass
class PesdbCard:
    position: str
    name: str
    team: str
    nationality: str
    height: str
    weight: str
    age: int
    ovr: int


@dataclass
class PesdbPlayerData:
    name: str
    highest_ovr: int
    base_ovr: int
    cards_count: int
    position: str
    team: str
    age: int | None
    height: str
    weight: str
    all_cards: list[PesdbCard] = field(default_factory=list)


class PesdbClient:
    BASE_URL = "https://pesdb.net/efootball/"

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True)
        return self._client

    @_PESDB_RETRY
    async def _get(self, url: str) -> str:
        client = await self._ensure_client()
        try:
            r = await client.get(url)
            r.raise_for_status()
            return r.text
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise ApiRateLimitError(f"Rate limited on {url}")
            raise ApiError(f"HTTP {e.response.status_code} on {url}: {e}")
        except httpx.TimeoutException as e:
            raise ApiConnectionError(f"Timeout on {url}: {e}")
        except httpx.NetworkError as e:
            raise ApiConnectionError(f"Network error on {url}: {e}")

    async def search_player(self, name: str) -> list[PesdbCard]:
        query = name.strip().replace(" ", "+")
        url = f"{self.BASE_URL}?name={query}&all=1"
        html = await self._get(url)
        return self._parse_table(html)

    @staticmethod
    def _parse_table(html: str) -> list[PesdbCard]:
        cards: list[PesdbCard] = []
        table_match = re.search(
            r'<table[^>]*class="[^"]*players[^"]*"[^>]*>(.*?)</table>',
            html,
            re.DOTALL | re.IGNORECASE,
        )
        if not table_match:
            return cards

        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", table_match.group(1), re.DOTALL)

        for row_html in rows:
            if "<th" in row_html:
                continue

            cells = re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.DOTALL)
            if len(cells) < 8:
                continue

            pos_raw = re.sub(r"<[^>]+>", "", cells[0]).strip() if len(cells) > 0 else ""
            name_raw = re.sub(r"<[^>]+>", "", cells[1]).strip() if len(cells) > 1 else ""
            team_raw = re.sub(r"<[^>]+>", "", cells[2]).strip() if len(cells) > 2 else ""
            nat_raw = re.sub(r"<[^>]+>", "", cells[3]).strip() if len(cells) > 3 else ""
            height_raw = re.sub(r"<[^>]+>", "", cells[4]).strip() if len(cells) > 4 else ""
            weight_raw = re.sub(r"<[^>]+>", "", cells[5]).strip() if len(cells) > 5 else ""
            age_raw = re.sub(r"<[^>]+>", "", cells[6]).strip() if len(cells) > 6 else ""
            ovr_raw = re.sub(r"<[^>]+>", "", cells[7]).strip() if len(cells) > 7 else ""

            if not name_raw or not ovr_raw:
                continue

            try:
                ovr = int(ovr_raw)
            except ValueError:
                continue

            age: int | None = None
            try:
                age = int(age_raw)
            except ValueError:
                pass

            cards.append(
                PesdbCard(
                    position=pos_raw,
                    name=name_raw,
                    team=team_raw,
                    nationality=nat_raw,
                    height=height_raw,
                    weight=weight_raw,
                    age=age or 0,
                    ovr=ovr,
                )
            )

        return cards

    async def get_player_data(self, name: str) -> PesdbPlayerData | None:
        cards = await self.search_player(name)
        if not cards:
            return None

        name_lower = name.lower().strip()
        matched = [c for c in cards if c.name.lower().strip() == name_lower]

        if not matched:
            from rapidfuzz import fuzz

            scored = [(fuzz.ratio(name_lower, c.name.lower().strip()) / 100.0, c) for c in cards]
            scored.sort(key=lambda x: x[0], reverse=True)
            best_ratio = scored[0][0] if scored else 0.0
            matched = [c for s, c in scored if s > 0.6] if best_ratio > 0.6 else cards[:1]

        if not matched:
            matched = cards[:1]

        highest = max(matched, key=lambda c: c.ovr)
        base = min(matched, key=lambda c: c.ovr)

        return PesdbPlayerData(
            name=highest.name,
            highest_ovr=highest.ovr,
            base_ovr=base.ovr,
            cards_count=len(matched),
            position=highest.position,
            team=highest.team,
            age=highest.age or None,
            height=highest.height,
            weight=highest.weight,
            all_cards=matched,
        )

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
