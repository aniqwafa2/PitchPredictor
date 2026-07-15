from src.database.models import init_db
from src.database.repository import MyPlayersRepo
from src.recommendation.engine import RecommendationEngine
from src.ui.output import print_info, print_table

rec_engine = RecommendationEngine()


def roster_cmd() -> None:
    init_db()
    repo = MyPlayersRepo()
    entries = repo.list_with_predictions()
    if not entries:
        print_info("No players in your roster. Use `track` to add players.")
        return
    headers = ["ID", "Player", "Score", "Prob", "Rec", "Reason"]
    rows: list[list[str]] = []
    for e in entries:
        score_val = e.get("potential_score")
        prob_val = e.get("upgrade_probability")
        rec_val = e.get("recommendation")
        reason = ""
        if score_val is not None and rec_val is not None:
            reason = rec_engine.evaluate(
                {"potential_score": score_val, "upgrade_probability": prob_val or 0}
            )["reason"]
        rows.append(
            [
                str(e["player_id"]),
                e["name"][:21],
                str(score_val) if score_val is not None else "N/A",
                f"{prob_val:.0%}" if prob_val is not None else "N/A",
                str(rec_val) if rec_val is not None else "N/A",
                reason[:50],
            ]
        )
    print_table(headers, rows)
