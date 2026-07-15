from src.core.orchestrator import PredictionOrchestrator
from src.database.models import init_db
from src.database.repository import PlayerRepo
from src.ui.output import print_error, print_info
from src.ui.presenter import format_prediction

player_repo = PlayerRepo()
orchestrator = PredictionOrchestrator()


def predict_cmd(player_id: int) -> None:
    init_db()
    p = player_repo.find_by_id(player_id)
    if not p:
        print_error(f"Player ID {player_id} not found")
        return
    result = orchestrator.predict_and_recommend(player_id)
    if result:
        rec, scores, ef = result
        format_prediction(p["name"], rec, result={"scores": scores, "efootball_data": ef})
    else:
        print_info(f"Not enough data to predict for {p['name']}")


def predict_all_cmd() -> None:
    init_db()
    results = orchestrator.predict_all()
    for r in results:
        action = r["action"]
        if action == "INSUFFICIENT_DATA":
            print_info(f"{r['name']:<25} Insufficient data")
        else:
            print_info(f"{r['name']:<25}  -> {action}")
