import asyncio

from src.data_sync.scheduler import start_scheduler
from src.database.models import init_db
from src.ui.output import print_info


async def schedule_cmd(hour: int = 6, minute: int = 0) -> None:
    init_db()
    print_info(f"Starting scheduler. Will sync daily at {hour:02d}:{minute:02d}")
    print_info("Press Ctrl+C to stop.")
    try:
        await start_scheduler(hour, minute)
    except asyncio.CancelledError:
        print_info("Scheduler stopped.")
