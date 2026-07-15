from typing import Any

from src.core.exceptions import PitchPredictorError
from src.database.repository import (
    MatchAppearanceRepo,
    PlayerRepo,
    PredictionRepo,
    SeasonStatsRepo,
)
from src.engine.calculator import CalculatorEngine
from src.recommendation.engine import RecommendationEngine


class OrchestratorError(PitchPredictorError):
    pass


class PredictionOrchestrator:
    def __init__(
        self,
        player_repo: PlayerRepo | None = None,
        stats_repo: SeasonStatsRepo | None = None,
        match_repo: MatchAppearanceRepo | None = None,
        prediction_repo: PredictionRepo | None = None,
        calc: CalculatorEngine | None = None,
        rec_engine: RecommendationEngine | None = None,
    ) -> None:
        self.player_repo = player_repo or PlayerRepo()
        self.stats_repo = stats_repo or SeasonStatsRepo()
        self.match_repo = match_repo or MatchAppearanceRepo()
        self.prediction_repo = prediction_repo or PredictionRepo()
        self.calc = calc or CalculatorEngine()
        self.rec_engine = rec_engine or RecommendationEngine()

    def predict_and_recommend(
        self, player_id: int, baseline_rating: float | None = None
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None] | None:
        if baseline_rating is None:
            ef_data = self.player_repo.get_efootball_data(player_id)
            baseline_rating = float(ef_data["ovr"]) if ef_data else None
        else:
            ef_data = {"ovr": int(baseline_rating), "base_ovr": int(baseline_rating)}
            self.player_repo.save_efootball_data(
                player_id, int(baseline_rating), int(baseline_rating)
            )

        scores = self.calc.calculate(player_id, baseline_rating=baseline_rating)
        if scores is None:
            return None
        rec = self.rec_engine.evaluate(scores, player_id=player_id)
        self.prediction_repo.save(
            player_id,
            scores["potential_score"],
            scores["upgrade_probability"],
            rec["action"],
            form_score=scores["form_score"],
            performance_score=scores["performance_score"],
            sentiment_score=scores["sentiment_score"],
            consistency_score=scores["consistency_score"],
            reputation_score=scores["reputation_score"],
        )
        return rec, scores, ef_data

    def predict_guest(self, scores: dict[str, Any]) -> dict[str, Any]:
        rec = self.rec_engine.evaluate(scores, player_id=None)
        return rec

    def predict_all(self) -> list[dict[str, str]]:
        results: list[dict[str, str]] = []
        for p in self.player_repo.list_all():
            result = self.predict_and_recommend(p["id"])
            if result is not None:
                rec, _scores, _ef = result
                results.append({"name": p["name"], "action": rec["action"]})
            else:
                results.append({"name": p["name"], "action": "INSUFFICIENT_DATA"})
        return results
