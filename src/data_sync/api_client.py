import asyncio
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.config import config
from src.core.exceptions import ApiConnectionError, ApiError, ApiNotFoundError, ApiRateLimitError

_API_RETRY = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((ApiConnectionError, ApiRateLimitError)),
    reraise=True,
)

SPORTSCORE_BASE = "https://sportscore.com/api/widget"


@dataclass
class PlayerInfo:
    name: str
    slug: str
    position: str | None
    team: str | None
    competition: str | None
    nationality: str | None
    hash: str | None = None


@dataclass
class PlayerSearchResult:
    name: str
    slug: str
    team: str | None
    competition: str | None
    position: str | None
    nationality: str | None
    confidence: float
    hash: str | None = None


@dataclass
class PlayerStats:
    matches: int
    goals: int
    assists: int
    minutes: int
    rating: int | None = None
    shots: int = 0
    shots_on_target: int = 0
    passes: int = 0
    passes_accuracy: int = 0
    tackles: int = 0
    interceptions: int = 0
    dribbles: int = 0
    key_passes: int = 0


NATIONAL_TEAM_MAP: dict[str, str] = {
    "usa": "united-states",
    "united states": "united-states",
    "uk": "england",
    "korea republic": "south-korea",
    "south korea": "south-korea",
    "côte d'ivoire": "ivory-coast",
    "ivory coast": "ivory-coast",
    "dr congo": "congo-dr",
    "congo dr": "congo-dr",
    "bosnia": "bosnia-herzegovina",
}

NATIONAL_TEAM_SLUGS: frozenset[str] = frozenset(
    {
        # UEFA
        "albania",
        "andorra",
        "armenia",
        "austria",
        "azerbaijan",
        "belarus",
        "belgium",
        "bosnia-herzegovina",
        "bulgaria",
        "croatia",
        "cyprus",
        "czech-republic",
        "czechia",
        "denmark",
        "england",
        "estonia",
        "faroe-islands",
        "finland",
        "france",
        "georgia",
        "germany",
        "gibraltar",
        "greece",
        "hungary",
        "iceland",
        "israel",
        "italy",
        "kazakhstan",
        "kosovo",
        "latvia",
        "liechtenstein",
        "lithuania",
        "luxembourg",
        "malta",
        "moldova",
        "montenegro",
        "netherlands",
        "north-macedonia",
        "norway",
        "poland",
        "portugal",
        "republic-of-ireland",
        "ireland",
        "romania",
        "russia",
        "san-marino",
        "scotland",
        "serbia",
        "slovakia",
        "slovenia",
        "spain",
        "sweden",
        "switzerland",
        "turkey",
        "ukraine",
        "wales",
        # CONMEBOL
        "argentina",
        "bolivia",
        "brazil",
        "chile",
        "colombia",
        "ecuador",
        "paraguay",
        "peru",
        "uruguay",
        "venezuela",
        # CONCACAF
        "canada",
        "costa-rica",
        "cuba",
        "el-salvador",
        "guatemala",
        "haiti",
        "honduras",
        "jamaica",
        "mexico",
        "nicaragua",
        "panama",
        "trinidad-and-tobago",
        "united-states",
        # CAF
        "algeria",
        "angola",
        "benin",
        "botswana",
        "burkina-faso",
        "burundi",
        "cameroon",
        "cape-verde",
        "central-african-republic",
        "chad",
        "comoros",
        "congo",
        "congo-dr",
        "ivory-coast",
        "djibouti",
        "egypt",
        "equatorial-guinea",
        "eritrea",
        "ethiopia",
        "gabon",
        "gambia",
        "ghana",
        "guinea",
        "guinea-bissau",
        "kenya",
        "lesotho",
        "liberia",
        "libya",
        "madagascar",
        "malawi",
        "mali",
        "mauritania",
        "mauritius",
        "morocco",
        "mozambique",
        "namibia",
        "niger",
        "nigeria",
        "rwanda",
        "sao-tome-and-principe",
        "senegal",
        "seychelles",
        "sierra-leone",
        "somalia",
        "south-africa",
        "south-sudan",
        "sudan",
        "swaziland",
        "eswatini",
        "tanzania",
        "togo",
        "tunisia",
        "uganda",
        "zambia",
        "zimbabwe",
        # AFC
        "afghanistan",
        "australia",
        "bahrain",
        "bangladesh",
        "bhutan",
        "brunei",
        "cambodia",
        "china",
        "chinese-taipei",
        "taiwan",
        "guam",
        "hong-kong",
        "india",
        "indonesia",
        "iran",
        "iraq",
        "japan",
        "jordan",
        "kuwait",
        "kyrgyzstan",
        "laos",
        "lebanon",
        "macau",
        "malaysia",
        "maldives",
        "mongolia",
        "myanmar",
        "nepal",
        "north-korea",
        "oman",
        "pakistan",
        "palestine",
        "philippines",
        "qatar",
        "saudi-arabia",
        "singapore",
        "south-korea",
        "sri-lanka",
        "syria",
        "tajikistan",
        "thailand",
        "timor-leste",
        "turkmenistan",
        "united-arab-emirates",
        "uzbekistan",
        "vietnam",
        "yemen",
        # OFC
        "american-samoa",
        "cook-islands",
        "fiji",
        "new-caledonia",
        "new-zealand",
        "papua-new-guinea",
        "samoa",
        "solomon-islands",
        "tahiti",
        "tonga",
        "vanuatu",
    }
)


def resolve_national_team_slug(
    nationality: str | None,
    *,
    team_slug: str | None = None,
) -> str | None:
    if nationality:
        slug = nationality.lower().strip().replace(" ", "-")
        return NATIONAL_TEAM_MAP.get(slug, slug)
    if team_slug and team_slug in NATIONAL_TEAM_SLUGS:
        return team_slug
    return None


def infer_nationality_from_team(team_name: str | None) -> str | None:
    if not team_name:
        return None
    slug = team_name.lower().strip().replace(" ", "-")
    slug = NATIONAL_TEAM_MAP.get(slug, slug)
    if slug in NATIONAL_TEAM_SLUGS:
        return team_name
    return None


class SportScoreClient:
    def __init__(self, src: str | None = None) -> None:
        self.src = src or config.SPORTSCORE_SRC
        self._client: httpx.AsyncClient | None = None
        self._last_call = 0.0

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(15.0))
        return self._client

    async def _rate_limit(self) -> None:
        elapsed = asyncio.get_event_loop().time() - self._last_call
        if elapsed < 0.6:
            await asyncio.sleep(0.6 - elapsed)
        self._last_call = asyncio.get_event_loop().time()

    @_API_RETRY
    async def _get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        await self._rate_limit()
        params["src"] = self.src
        url = f"{SPORTSCORE_BASE}/{endpoint}/"
        client = await self._ensure_client()
        try:
            r = await client.get(url, params=params)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise ApiRateLimitError(f"Rate limited on {endpoint}")
            if e.response.status_code == 404:
                raise ApiNotFoundError(f"Resource not found: {endpoint}")
            raise ApiError(f"HTTP {e.response.status_code} on {endpoint}: {e}")
        except httpx.TimeoutException as e:
            raise ApiConnectionError(f"Timeout on {endpoint}: {e}")
        except httpx.NetworkError as e:
            raise ApiConnectionError(f"Network error on {endpoint}: {e}")

    async def get_player(
        self, slug: str, hash: str | None = None
    ) -> tuple[PlayerInfo, PlayerStats | None]:
        params: dict[str, object] = {"sport": "football", "slug": slug}
        if hash:
            params["hash"] = hash
        data = await self._get("player", params)
        p = data["player"]
        info = PlayerInfo(
            name=p["name"],
            slug=p["slug"],
            position=p.get("position"),
            team=None,
            competition=None,
            nationality=p.get("nationality") or p.get("country"),
            hash=hash,
        )
        stats_raw = data.get("stats")
        stats: PlayerStats | None = None
        if stats_raw:
            info.team = stats_raw.get("team")
            info.competition = stats_raw.get("competition")
            stats = PlayerStats(
                matches=stats_raw.get("matches", 0),
                goals=stats_raw.get("goals", 0),
                assists=stats_raw.get("assists", 0),
                minutes=stats_raw.get("minutes", 0),
                rating=stats_raw.get("rating", 0),
                shots=stats_raw.get("shots", 0),
                shots_on_target=stats_raw.get("shots_on_target", 0),
                passes=stats_raw.get("passes", 0),
                passes_accuracy=stats_raw.get("passes_accuracy", 0),
                tackles=stats_raw.get("tackles", 0),
                interceptions=stats_raw.get("interceptions", 0),
                dribbles=stats_raw.get("dribbles", 0),
                key_passes=stats_raw.get("key_passes", 0),
            )
        return info, stats

    async def get_team_matches(self, team_slug: str, limit: int = 20) -> list[dict[str, Any]]:
        data = await self._get("team", {"sport": "football", "slug": team_slug, "limit": limit})
        return data.get("matches", [])

    async def get_match_detail(self, match_slug: str) -> dict[str, Any] | None:
        try:
            data = await self._get("match", {"sport": "football", "slug": match_slug})
            return data.get("match")
        except ApiError:
            return None

    @staticmethod
    def _normalize_query(name: str) -> str:
        return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")

    async def search_player(self, name: str) -> list[PlayerSearchResult]:
        name = self._normalize_query(name)
        url = "https://sportscore.com/search/"
        try:
            await self._rate_limit()
            client = await self._ensure_client()
            r = await client.get(url, params={"q": name})
            if r.status_code == 200:
                raw = self._parse_search_html(r.text)
                return self._parse_search_results(raw, name)
            return []
        except httpx.HTTPError:
            return []

    @staticmethod
    def _parse_search_html(html: str) -> list[dict[str, Any]]:
        players: list[dict[str, Any]] = []
        list_match = re.search(r'<ul class="sc-search__list">(.*?)</ul>', html, re.DOTALL)
        if not list_match:
            return players
        items = re.findall(
            r'<li><a href="/football/player/([^/]+)/([^/]+)/">.*?'
            + r'<span class="label">(.*?)</span>.*?'
            + r'<span class="sub">(.*?)</span>',
            list_match.group(1),
            re.DOTALL,
        )
        for slug, _hash, name_raw, sub_raw in items:
            name = name_raw.strip()
            sub = sub_raw.strip()
            team = sub
            competition: str | None = None
            if " • " in sub:
                parts = sub.split(" • ", 1)
                team = parts[0].strip()
                competition = parts[1].strip() or None
            players.append(
                {
                    "name": name,
                    "slug": slug,
                    "hash": _hash,
                    "team": team,
                    "competition": competition,
                    "position": None,
                    "nationality": None,
                }
            )
        return players

    @staticmethod
    def _parse_search_results(
        results: list[dict[str, Any]],
        query: str,
    ) -> list[PlayerSearchResult]:
        from rapidfuzz import fuzz

        parsed: list[PlayerSearchResult] = []
        query_lower = SportScoreClient._normalize_query(query).lower().strip()
        for r in results:
            rname = r.get("name", "")
            if not rname:
                continue
            ratio = fuzz.ratio(query_lower, rname.lower()) / 100.0
            parsed.append(
                PlayerSearchResult(
                    name=rname,
                    slug=r.get("slug", ""),
                    team=r.get("team") or r.get("club"),
                    competition=r.get("competition") or r.get("league"),
                    position=r.get("position"),
                    nationality=r.get("nationality") or r.get("country"),
                    confidence=round(ratio, 3),
                    hash=r.get("hash"),
                )
            )
        parsed.sort(key=lambda x: x.confidence, reverse=True)
        return parsed

    async def _enrich_match(
        self, m: dict[str, Any], player_slug: str, team_slug: str
    ) -> dict[str, Any] | None:
        slug = self._extract_slug(m.get("url", ""))
        if not slug:
            return None
        detail = await self.get_match_detail(slug)
        if not detail:
            return None
        appeared = self._player_in_lineup(player_slug, detail)
        if not appeared:
            return None
        goals = self._player_goals(player_slug, detail)
        return {
            "match_date": m["time"][:10],
            "competition": m.get("competition", ""),
            "opponent": m["away"] if m["home"] != team_slug else m["home"],
            "is_home": m["home"] == team_slug,
            "home_score": m.get("home_score"),
            "away_score": m.get("away_score"),
            "minutes_played": 90 if appeared.get("started") else 30,
            "goals": goals,
            "assists": 0,
            "started": appeared.get("started", False),
            "match_slug": slug,
        }

    async def get_player_recent_matches(
        self, player_slug: str, team_slug: str | None
    ) -> list[dict[str, Any]]:
        if not team_slug:
            return []
        try:
            matches = await self.get_team_matches(team_slug, limit=20)
        except ApiNotFoundError:
            return []
        tasks = [self._enrich_match(m, player_slug, team_slug) for m in matches]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r is not None]

    @staticmethod
    def _extract_slug(url: str) -> str:
        return url.strip("/").split("/")[-1] if url else ""

    @staticmethod
    def _player_in_lineup(player_slug: str, match: dict[str, Any]) -> dict[str, Any]:
        lineups = match.get("lineups") or {}
        name_lookup = player_slug.replace("-", " ").title()
        for side in ("home_xi", "away_xi", "home_subs", "away_subs"):
            for p in lineups.get(side, []):
                if name_lookup in p.get("name", ""):
                    return {"started": side in ("home_xi", "away_xi")}
        return {}

    @staticmethod
    def _player_goals(player_slug: str, match: dict[str, Any]) -> int:
        name_lookup = player_slug.replace("-", " ").title()
        count = 0
        for inc in match.get("incidents", []):
            if inc.get("type") == "Goal" and name_lookup in inc.get("player", ""):
                count += 1
        return count

    SPORTSCORE_WEB = "https://sportscore.com"

    async def scrape_player_page(
        self, slug: str, hash: str | None = None
    ) -> dict[str, object] | None:
        if not hash:
            return None
        url = f"{self.SPORTSCORE_WEB}/football/player/{slug}/{hash}/"
        try:
            await self._rate_limit()
            client = await self._ensure_client()
            r = await client.get(url, timeout=httpx.Timeout(15.0))
            if r.status_code != 200:
                return None
            html = r.text
        except httpx.HTTPError:
            return None

        result: dict[str, object] = {}

        age = self._extract_age(html)
        if age is not None:
            result["age"] = age

        position = self._extract_position(html)
        if position:
            result["position"] = position

        season_stats = self._extract_season_summary(html)
        if season_stats:
            result["season_stats"] = season_stats

        match_log = self._extract_match_log(html)
        if match_log:
            result["match_log"] = match_log

        attributes = self._extract_attributes(html)
        if attributes:
            result["attributes"] = attributes

        team, competition = self._extract_team_info(html)
        if team:
            result["team"] = team
        if competition:
            result["competition"] = competition

        return result if result else None

    @staticmethod
    def _extract_age(html: str) -> int | None:
        patterns = [
            r"Age[:\s]*</span>\s*<span[^>]*>\s*(\d+)",
            r"<span[^>]*>Age[:\s]*</span>\s*<strong[^>]*>\s*(\d+)",
            r"(?:^|\n)[^<]*?(\d+)\s*years?\s*old",
            r'age["\']:\s*["\'](\d+)',
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                return int(m.group(1))
        birth_match = re.search(
            r"(?:Birth|Born|Date of birth)[:\s]*</span>\s*<span[^>]*>\s*(\d{4})",
            html,
            re.IGNORECASE,
        )
        if birth_match:
            from datetime import datetime

            return datetime.now().year - int(birth_match.group(1))
        return None

    @staticmethod
    def _extract_position(html: str) -> str | None:
        patterns = [
            r"Position[:\s]*</span>\s*<span[^>]*>\s*([^<]+)",
            r"<span[^>]*>Position[:\s]*</span>\s*<strong[^>]*>\s*([^<]+)",
            r"(?:Midfielder|Forward|Defender|Goalkeeper)",
        ]
        for pat in patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                pos = m.group(1) if m.lastindex else m.group(0)
                return pos.strip()
        return None

    @staticmethod
    def _extract_season_summary(html: str) -> dict[str, int] | None:
        table_match = re.search(
            r'class="[^"]*season[^"]*stats[^"]*"[^>]*>.*?</table>',
            html,
            re.DOTALL | re.IGNORECASE,
        )
        if not table_match:
            table_match = re.search(
                r"(?:Season|Total|Career)\s*(?:Stats|Statistics)",
                html,
                re.DOTALL | re.IGNORECASE,
            )

        td_pattern = re.compile(r"<td[^>]*>\s*(\d+)\s*</td>")
        numbers = td_pattern.findall(html)
        if len(numbers) >= 3:
            apps_val = int(numbers[0]) if len(numbers) > 0 else 0
            goals_val = int(numbers[1]) if len(numbers) > 1 else 0
            assists_val = int(numbers[2]) if len(numbers) > 2 else 0
            return {"apps": apps_val, "goals": goals_val, "assists": assists_val}

        stats_js = re.search(
            r'"stats"\s*:\s*\[([^\]]+)\]',
            html,
            re.DOTALL,
        )
        if stats_js:
            vals = re.findall(r"\d+", stats_js.group(1))
            if len(vals) >= 3:
                return {
                    "apps": int(vals[0]),
                    "goals": int(vals[1]),
                    "assists": int(vals[2]),
                }
        return None

    @staticmethod
    def _extract_match_log(html: str) -> list[dict[str, object]]:
        matches: list[dict[str, object]] = []
        table_match = re.search(
            r'class="[^"]*matches[^"]*"[^>]*>.*?(<table[^>]*>.*?</table>)',
            html,
            re.DOTALL | re.IGNORECASE,
        )
        if not table_match:
            table_match = re.search(
                r"(?:Recent\s+Matches|Match\s+Log|Appearances)\s*</th>\s*</tr>\s*(<tr[^>]*>.*?)</table>",
                html,
                re.DOTALL | re.IGNORECASE,
            )

        row_pattern = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
        if table_match:
            rows = row_pattern.findall(table_match.group(1))
        else:
            rows = row_pattern.findall(html)

        for row_html in rows:
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row_html, re.DOTALL)
            if len(cells) < 4:
                continue
            cells = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
            date_match = re.search(r"\d{4}[-/]\d{2}[-/]\d{2}", cells[0])
            if not date_match:
                continue
            match_dict: dict[str, object] = {
                "match_date": date_match.group(0).replace("/", "-"),
            }
            if len(cells) > 1:
                match_dict["competition"] = cells[1]
            if len(cells) > 2:
                match_dict["opponent"] = cells[2]
            numeric_vals = []
            for cell in cells[3:]:
                cell_nums = re.findall(r"\d+", cell)
                for n in cell_nums:
                    numeric_vals.append(int(n))
            # Assume last 3 numeric values are [minutes, goals, assists]
            minutes_val = (
                numeric_vals[-3]
                if len(numeric_vals) >= 3
                else (numeric_vals[-1] if numeric_vals else 0)
            )
            goals_val = numeric_vals[-2] if len(numeric_vals) >= 2 else 0
            assists_val = numeric_vals[-1] if len(numeric_vals) >= 1 else 0
            if minutes_val > 120:
                minutes_val = 90 if minutes_val > 120 else minutes_val
                # Shift: if first value is >120, it might be a scoreline, re-align
                if len(numeric_vals) >= 4:
                    minutes_val = numeric_vals[-3] if numeric_vals[-3] <= 120 else 90
                    goals_val = numeric_vals[-2]
                    assists_val = numeric_vals[-1]
            match_dict["minutes_played"] = minutes_val
            match_dict["goals"] = goals_val
            match_dict["assists"] = assists_val
            match_dict["started"] = 1 if minutes_val >= 45 else 0
            matches.append(match_dict)

        return matches

    @staticmethod
    def _extract_attributes(html: str) -> dict[str, float] | None:
        attrs: dict[str, float] = {}
        attr_pattern = re.compile(
            r'data-(?:attribute|attr)="(\w+)"[^>]*>\s*(\d+(?:\.\d+)?)',
            re.IGNORECASE,
        )
        for m in attr_pattern.finditer(html):
            attrs[m.group(1)] = float(m.group(2))
        radar_pattern = re.compile(
            r'"label"\s*:\s*"([^"]+)"\s*,\s*"value"\s*:\s*(\d+(?:\.\d+)?)',
        )
        for m in radar_pattern.finditer(html):
            attrs[m.group(1).lower()] = float(m.group(2))
        return attrs if attrs else None

    @staticmethod
    def _extract_team_info(html: str) -> tuple[str | None, str | None]:
        team = None
        competition = None
        team_patterns = [
            r"Team[:\s]*</span>\s*<span[^>]*>\s*([^<]+)",
            r"Club[:\s]*</span>\s*<span[^>]*>\s*([^<]+)",
            r'class="[^"]*team[^"]*"[^>]*>\s*([^<]+)',
        ]
        for pat in team_patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                team = m.group(1).strip()
                break

        comp_patterns = [
            r"League[:\s]*</span>\s*<span[^>]*>\s*([^<]+)",
            r"Competition[:\s]*</span>\s*<span[^>]*>\s*([^<]+)",
        ]
        for pat in comp_patterns:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                competition = m.group(1).strip()
                break
        if not competition:
            breadcrumb = re.search(
                r"football.*?player.*?/\w+.*?>\s*([^<]+)\s*<",
                html,
                re.IGNORECASE,
            )
            if breadcrumb:
                competition = breadcrumb.group(1).strip()

        return team, competition

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
