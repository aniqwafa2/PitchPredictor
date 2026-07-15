from src.data_sync.api_client import PlayerInfo
from src.database.models import init_db
from src.guest.analyzer import GuestAnalyzer
from src.ui.output import print_error, print_info
from src.ui.presenter import format_prediction


async def guest_cmd(name: str) -> None:
    init_db()
    analyzer = GuestAnalyzer()
    try:
        result = await analyzer.analyze(name)
        if "error" in result:
            print_error(result["error"])
            return

        rec = result["recommendation"]
        info = result.get("player_info", {})
        rname = info.name if isinstance(info, PlayerInfo) else info.get("name", name)

        format_prediction(rname, rec, result=result)

        choice = input("\nSave this player to your collection? (y/N): ").strip().lower()
        if choice == "y":
            pid = GuestAnalyzer.save_to_collection(result)
            if pid:
                print_info(f"Player saved to collection (ID: {pid}).")
            else:
                print_error("Failed to save player.")
    finally:
        await analyzer.close()
