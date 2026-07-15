from typing import Any

from src.core.exceptions import ApiError
from src.data_sync.api_client import (
    PlayerInfo,
    PlayerStats,
    SportScoreClient,
    infer_nationality_from_team,
    resolve_national_team_slug,
)
from src.data_sync.pesdb_client import PesdbClient
from src.database.repository import (
    MatchAppearanceRepo,
    MyPlayersRepo,
    PlayerRepo,
    PredictionRepo,
    SeasonStatsRepo,
)
from src.engine.calculator import CalculatorEngine, MatchAppearanceData, SeasonStatsData
from src.recommendation.engine import RecommendationEngine
from src.ui.selector import select_from_api


class GuestAnalyzer:
    def __init__(
        self, api: SportScoreClient | None = None, pesdb: PesdbClient | None = None
    ) -> None:
        self.api = api or SportScoreClient()
        self.pesdb = pesdb or PesdbClient()
        self.calc = CalculatorEngine()
        self.rec_engine = RecommendationEngine()

    async def analyze(self, name: str) -> dict[str, Any]:
        db_players = PlayerRepo().find_by_name(name)
        if db_players:
            return await self._analyze_db_player(db_players[0])

        print(f"Player '{name}' not found in local database.")
        choice = input("Fetch data from the internet? (y/N): ").strip().lower()
        if choice != "y":
            return {"error": "Analysis cancelled."}

        return await self._analyze_external(name)

    async def _analyze_db_player(self, player: dict[str, Any]) -> dict[str, Any]:
        pid = player["id"]
        name = player["name"]

        ef_data = PlayerRepo().get_efootball_data(pid)
        baseline_rating: float | None = None
        if ef_data:
            baseline_rating = float(ef_data["ovr"])

        try:
            pesdb_data = await self.pesdb.get_player_data(name)
            if pesdb_data:
                baseline_rating = float(pesdb_data.highest_ovr)
                if not ef_data:
                    PlayerRepo().save_efootball_data(
                        pid, pesdb_data.highest_ovr, pesdb_data.base_ovr
                    )
                ef_data = {
                    "ovr": pesdb_data.highest_ovr,
                    "base_ovr": pesdb_data.base_ovr,
                    "cards_count": pesdb_data.cards_count,
                    "position": pesdb_data.position,
                    "team": pesdb_data.team,
                    "age": pesdb_data.age,
                    "height": pesdb_data.height,
                    "weight": pesdb_data.weight,
                    "name": pesdb_data.name,
                }
        except ApiError:
            pass

        scores = self.calc.calculate(pid, baseline_rating=baseline_rating)
        if scores is None:
            return {"error": f"Insufficient data for {name}"}
        rec = self.rec_engine.evaluate(scores, player_id=None)
        return {
            "player_info": {
                "id": pid,
                "name": name,
                "slug": player.get("slug"),
                "position": player.get("position"),
                "team": player.get("team"),
            },
            "scores": scores,
            "recommendation": rec,
            "efootball_data": ef_data,
            "source": "database",
            "player_id": pid,
        }

    async def _analyze_external(self, name: str) -> dict[str, Any]:
        try:
            results = await self.api.search_player(name)
        except ApiError as e:
            return {"error": f"External API error: {e}"}

        if not results:
            return {"error": f"Player '{name}' not found in external sources."}

        selected = select_from_api(results)
        if selected is None:
            return {"error": "Selection cancelled."}

        try:
            player_hash = selected.hash
            info, stats = await self.api.get_player(selected.slug, player_hash)

            if not info.nationality:
                inferred = infer_nationality_from_team(info.team or selected.team)
                if inferred:
                    info = PlayerInfo(
                        name=info.name,
                        slug=info.slug,
                        position=info.position,
                        team=info.team,
                        competition=info.competition,
                        nationality=inferred,
                    )

            scraped_age: int | None = None
            scraped_team: str | None = info.team
            scraped_league: str | None = info.competition
            scraped: dict[str, object] | None = None

            if stats is None and player_hash:
                scraped = await self.api.scrape_player_page(selected.slug, player_hash)
                if scraped:
                    ss_raw = scraped.get("season_stats")
                    if isinstance(ss_raw, dict):
                        ss: dict[str, object] = ss_raw
                        from typing import cast

                        stats = PlayerStats(
                            matches=cast(int, ss.get("apps", 0)),
                            goals=cast(int, ss.get("goals", 0)),
                            assists=cast(int, ss.get("assists", 0)),
                            minutes=0,
                        )
                        team_val = scraped.get("team")
                        if isinstance(team_val, str):
                            info.team = team_val
                        comp_val = scraped.get("competition")
                        if isinstance(comp_val, str):
                            info.competition = comp_val
                    age_val = scraped.get("age")
                    if isinstance(age_val, int):
                        scraped_age = age_val
                    scraped_team_val = scraped.get("team")
                    if isinstance(scraped_team_val, str):
                        scraped_team = scraped_team_val
                    scraped_league_val = scraped.get("competition")
                    if isinstance(scraped_league_val, str):
                        scraped_league = scraped_league_val

            team_slug = info.team.lower().replace(" ", "-") if info.team else None
            matches_dict = await self.api.get_player_recent_matches(selected.slug, team_slug)

            if stats is None and player_hash and scraped:
                ml_raw = scraped.get("match_log")
                if isinstance(ml_raw, list):
                    ml_typed: list[dict[str, object]] = ml_raw  # type: ignore[assignment]
                    matches_dict = [dict(m.items()) for m in ml_typed]  # type: ignore[misc]

            nt_slug = resolve_national_team_slug(info.nationality)
            if nt_slug and info.nationality and not scraped_age:
                nt_raw = await self.api.get_player_recent_matches(selected.slug, nt_slug)
                matches_dict.extend(nt_raw)
        except ApiError as e:
            return {"error": f"Failed to fetch player data: {e}"}

        efootball_data: dict[str, object] | None = None
        baseline_rating: float | None = None
        try:
            pesdb_data = await self.pesdb.get_player_data(name)
            if pesdb_data:
                baseline_rating = float(pesdb_data.highest_ovr)
                efootball_data = {
                    "ovr": pesdb_data.highest_ovr,
                    "base_ovr": pesdb_data.base_ovr,
                    "cards_count": pesdb_data.cards_count,
                    "position": pesdb_data.position,
                    "team": pesdb_data.team,
                    "age": pesdb_data.age,
                    "height": pesdb_data.height,
                    "weight": pesdb_data.weight,
                    "name": pesdb_data.name,
                }
        except ApiError:
            pass

        season_data = self._stats_to_data(stats)
        match_data = [self._match_to_data(m) for m in matches_dict]

        scores = self.calc.calculate_from_data(
            season_data,
            match_data,
            team_name=scraped_team or info.team or selected.team,
            league_name=scraped_league or info.competition or selected.competition,
            age=scraped_age,
            baseline_rating=baseline_rating,
        )
        if scores is None:
            return {"error": f"Insufficient data for {info.name}"}

        rec = self.rec_engine.evaluate(scores, player_id=None)

        return {
            "player_info": info,
            "season_stats": stats,
            "match_appearances": matches_dict,
            "scores": scores,
            "recommendation": rec,
            "efootball_data": efootball_data,
            "source": "external",
            "player_id": None,
        }

    @staticmethod
    def save_to_collection(result: dict[str, Any]) -> int | None:
        if result["source"] == "database":
            pid = result["player_id"]
            MyPlayersRepo().add(pid)
            _save_prediction(pid, result["scores"], result["recommendation"])
            return pid

        info: PlayerInfo = result["player_info"]
        stats: PlayerStats | None = result.get("season_stats")
        matches: list[dict[str, Any]] = result.get("match_appearances", [])

        nationality = info.nationality
        if not nationality:
            inferred = infer_nationality_from_team(info.team)
            if inferred:
                nationality = inferred

        team_slug = info.team.lower().replace(" ", "-") if info.team else None
        nt_slug = resolve_national_team_slug(nationality)

        pid = PlayerRepo().upsert(
            name=info.name,
            slug=info.slug,
            position=info.position,
            team=team_slug,
            league=info.competition,
            nationality=nationality,
            national_team=nt_slug,
        )

        if stats:
            SeasonStatsRepo().upsert(
                player_id=pid,
                competition=info.competition or "",
                team=info.team or "",
                matches=stats.matches,
                goals=stats.goals,
                assists=stats.assists,
                minutes=stats.minutes,
                rating=stats.rating,
                shots=stats.shots,
                shots_on_target=stats.shots_on_target,
                passes=stats.passes,
                passes_accuracy=stats.passes_accuracy,
                tackles=stats.tackles,
                interceptions=stats.interceptions,
                dribbles=stats.dribbles,
                key_passes=stats.key_passes,
            )

        if matches:
            MatchAppearanceRepo().bulk_upsert(pid, matches)

        ef = result.get("efootball_data")
        if ef:
            ovr = ef.get("ovr")
            base_ovr = ef.get("base_ovr")
            if ovr is not None and base_ovr is not None:
                PlayerRepo().save_efootball_data(pid, int(ovr), int(base_ovr))

        MyPlayersRepo().add(pid)
        _save_prediction(pid, result["scores"], result["recommendation"])

        return pid

    async def close(self) -> None:
        await self.api.close()
        await self.pesdb.close()

    @staticmethod
    def _stats_to_data(stats: PlayerStats | None) -> SeasonStatsData | None:
        if stats is None:
            return None
        return SeasonStatsData(
            matches=stats.matches,
            goals=stats.goals,
            assists=stats.assists,
            minutes=stats.minutes,
            rating=stats.rating,
            shots=stats.shots,
            shots_on_target=stats.shots_on_target,
            passes=stats.passes,
            passes_accuracy=stats.passes_accuracy,
            tackles=stats.tackles,
            interceptions=stats.interceptions,
            dribbles=stats.dribbles,
            key_passes=stats.key_passes,
        )

    @staticmethod
    def _match_to_data(m: dict[str, Any]) -> MatchAppearanceData:
        return MatchAppearanceData(
            match_date=m.get("match_date", ""),
            competition=m.get("competition", ""),
            opponent=m.get("opponent", ""),
            is_home=int(m.get("is_home", False)),
            home_score=m.get("home_score"),
            away_score=m.get("away_score"),
            minutes_played=m.get("minutes_played", 0),
            goals=m.get("goals", 0),
            assists=m.get("assists", 0),
            started=int(m.get("started", False)),
            match_slug=m.get("match_slug", ""),
        )


def _save_prediction(pid: int, scores: dict[str, Any], rec: dict[str, Any]) -> None:
    PredictionRepo().save(
        pid,
        scores["potential_score"],
        scores["upgrade_probability"],
        rec["action"],
        form_score=scores["form_score"],
        performance_score=scores["performance_score"],
        sentiment_score=scores["sentiment_score"],
        consistency_score=scores["consistency_score"],
        reputation_score=scores["reputation_score"],
    )
