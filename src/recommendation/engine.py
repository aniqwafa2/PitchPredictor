from typing import Any

import numpy as np

from src.database.repository import PredictionRepo
from src.recommendation import Recommendation

ZSCORE_MULTIPLIER = 2
ZSCORE_MIN_STD = 3.0
BASELINE_WINDOW = 5


class RecommendationEngine:
    def evaluate(
        self,
        scores: dict[str, Any],
        player_id: int | None = None,
    ) -> dict[str, Any]:
        score = scores["potential_score"]
        prob = scores["upgrade_probability"]

        baseline = self._get_baseline(player_id) if player_id else None

        if baseline and baseline["std"] > 0.01:
            z_score = float((score - baseline["mean"]) / baseline["std"])
        else:
            z_score = 0.0

        effective_score = score + (z_score * ZSCORE_MULTIPLIER)
        effective_score = max(0.0, min(100.0, effective_score))

        action, reason = self._threshold_rule(effective_score, prob)

        if z_score != 0.0:
            trend = "uptrend" if z_score > 0 else "downtrend"
            reason += f" | {trend} (z={z_score:+.2f}, adj: {score:.0f}→{effective_score:.0f})"

        return {
            "action": action.value,
            "reason": reason,
            "score": score,
            "probability": prob,
            "z_score": round(z_score, 2),
        }

    @staticmethod
    def _get_baseline(player_id: int) -> dict[str, Any] | None:
        predictions = PredictionRepo().get_recent(player_id, limit=BASELINE_WINDOW)
        if len(predictions) < 2:
            return None
        scores = [float(p["potential_score"]) for p in predictions]
        return {
            "mean": float(np.mean(scores)),
            "std": max(float(np.std(scores)), ZSCORE_MIN_STD),
        }

    @staticmethod
    def _threshold_rule(effective_score: float, prob: float) -> tuple[Recommendation, str]:
        if effective_score >= 60 and prob > 0.4:
            return Recommendation.KEEP, "Solid upgrade potential, worth keeping"
        if effective_score >= 45 and prob > 0.3:
            return Recommendation.KEEP, "Solid upgrade potential, worth keeping"
        if effective_score >= 35:
            return Recommendation.EVALUATE, "Uncertain — wait for more data"
        if effective_score >= 25:
            return Recommendation.WATCH, "Low data — consider scouting before using"
        return Recommendation.FUSE, "Low potential, safe to use as fusion material"
