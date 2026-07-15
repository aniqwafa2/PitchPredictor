from src.database.models import init_db
from src.database.repository import MyPlayersRepo, PlayerRepo
from src.ui.output import print_error, print_info

player_repo = PlayerRepo()


def track_cmd(player_id: int) -> None:
    init_db()
    p = player_repo.find_by_id(player_id)
    if not p:
        print_error(f"Player ID {player_id} not found. Add the player first via `player-add`.")
        return
    MyPlayersRepo().add(player_id)
    print_info(f"Tracked: {p['name']} (ID: {player_id})")
