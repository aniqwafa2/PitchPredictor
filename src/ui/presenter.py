from typing import Any

from src.recommendation import RECOMMENDATION_LABELS, Recommendation
from src.ui.output import print_detailed_result, print_result


def format_prediction(name: str, rec: dict[str, Any], result: dict[str, Any] | None = None) -> None:
    if result is not None:
        scores = result.get("scores")
        efootball_data = result.get("efootball_data")
        print_detailed_result(name, scores=scores, efootball_data=efootball_data, prediction=rec)
        return

    action: str = rec["action"]
    label: str = RECOMMENDATION_LABELS.get(Recommendation(action), action)
    score: float = rec.get("score", rec.get("potential_score", 0))
    prob: float = rec.get("probability", rec.get("upgrade_probability", 0))
    reason: str = rec.get("reason", "")
    print_result(name, score, prob, label, reason, action_key=action)
