from src.core.orchestrator import PredictionOrchestrator
from src.data_sync.api_client import SportScoreClient
from src.data_sync.news_scraper import fetch_sentiment
from src.data_sync.scheduler import sync_all, sync_player
from src.database.models import init_db
from src.database.repository import PlayerRepo
from src.ui.output import print_error, print_info, print_recommendation, spinner

player_repo = PlayerRepo()
orchestrator = PredictionOrchestrator()


async def sync_cmd(player_id: int | None = None) -> None:
    init_db()
    api = SportScoreClient()
    try:
        if player_id is not None:
            p = player_repo.find_by_id(player_id)
            if not p:
                print_error(f"Player ID {player_id} not found")
                return
            with spinner("Syncing player data..."):
                await sync_player(api, p["id"], p["slug"], name=p["name"])
                await fetch_sentiment(p["name"], p["id"])
            result = orchestrator.predict_and_recommend(p["id"])
            if result:
                rec, _scores, _ef = result
                print_recommendation(rec["action"], rec["reason"])
        else:
            with spinner("Syncing all players..."):
                results = await sync_all()
            for r in results:
                print_info(f"  {r['name']}: {r['rec']}")
    finally:
        await api.close()
