from src.database.models import init_db
from src.database.repository import PlayerRepo
from src.ui.output import confirm, print_error, print_info, print_success

player_repo = PlayerRepo()


def remove_cmd(player_id: int, force: bool = False) -> None:
    init_db()
    p = player_repo.find_by_id(player_id)
    if not p:
        print_error(f"Player ID {player_id} not found.")
        return

    print_info(f"Player: {p['name']} (ID: {p['id']})")
    print_info(f"  Slug:       {p['slug'] or 'N/A'}")
    print_info(f"  Team:       {p['team'] or 'N/A'}")
    print_info(f"  Position:   {p['position'] or 'N/A'}")

    if not force and not confirm(
        f"Remove {p['name']} and ALL associated data (stats, matches, predictions, sentiment)?",
        default=False,
    ):
        print_info("Cancelled.")
        return

    if player_repo.delete_with_dependencies(p["id"]):
        print_success(f"Removed {p['name']} and all associated data.")
    else:
        print_error("Failed to remove player.")
