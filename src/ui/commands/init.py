from src.database.models import init_db
from src.ui.output import print_info


def init_cmd() -> None:
    init_db()
    print_info("Database initialized")
