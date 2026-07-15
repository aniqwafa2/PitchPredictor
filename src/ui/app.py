import asyncio
import sys

import typer

from src.database.connection import close
from src.ui.commands.guest import guest_cmd
from src.ui.commands.init import init_cmd
from src.ui.commands.player import add_cmd, list_cmd
from src.ui.commands.predict import predict_all_cmd, predict_cmd
from src.ui.commands.remove import remove_cmd
from src.ui.commands.roster import roster_cmd
from src.ui.commands.schedule import schedule_cmd
from src.ui.commands.search import search_cmd
from src.ui.commands.sync import sync_cmd
from src.ui.commands.track import track_cmd
from src.ui.output import print_error

app = typer.Typer(
    name="pitchpredictor",
    help="FUT Auto-Scout & Trade AI - Player upgrade prediction tool",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


@app.command("init")
def init() -> None:
    try:
        init_cmd()
    except Exception as e:
        print_error(f"Init failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("player-add")
def player_add(
    name: str = typer.Argument(..., help="Player name (e.g. 'Erling Haaland')"),
    slug: str | None = typer.Option(None, "--slug", help="Skip search, use slug directly"),
) -> None:
    try:
        asyncio.run(add_cmd(name, slug))
    except Exception as e:
        print_error(f"Failed to add player: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("player-list")
def player_list() -> None:
    try:
        list_cmd()
    except Exception as e:
        print_error(f"Failed to list players: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("player-remove")
def player_remove(
    player_id: int = typer.Argument(..., help="Player ID from player-list"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
) -> None:
    try:
        remove_cmd(player_id, force)
    except Exception as e:
        print_error(f"Failed to remove player: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("sync")
def sync(
    player_id: int | None = typer.Option(
        None, "--player-id", "-id", help="Sync specific player by ID"
    ),
) -> None:
    try:
        asyncio.run(sync_cmd(player_id))
    except Exception as e:
        print_error(f"Sync failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("track")
def track(
    player_id: int = typer.Argument(..., help="Player ID from player-list"),
) -> None:
    try:
        track_cmd(player_id)
    except Exception as e:
        print_error(f"Failed to track player: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("roster")
def roster() -> None:
    try:
        roster_cmd()
    except Exception as e:
        print_error(f"Failed to show roster: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("predict")
def predict(
    player_id: int = typer.Argument(..., help="Player ID"),
) -> None:
    try:
        predict_cmd(player_id)
    except Exception as e:
        print_error(f"Prediction failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("predict-all")
def predict_all() -> None:
    try:
        predict_all_cmd()
    except Exception as e:
        print_error(f"Batch prediction failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("search")
def search(
    name: str = typer.Argument(..., help="Player name to search (e.g. 'Ronaldo')"),
) -> None:
    try:
        asyncio.run(search_cmd(name))
    except Exception as e:
        print_error(f"Search failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("guest-analyze")
def guest_analyze(
    name: str = typer.Argument(..., help="Player name to search and analyze"),
) -> None:
    try:
        asyncio.run(guest_cmd(name))
    except Exception as e:
        print_error(f"Guest analysis failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


@app.command("schedule")
def schedule(
    hour: int = typer.Option(6, "--hour", help="Sync hour (24h)"),
    minute: int = typer.Option(0, "--minute", help="Sync minute"),
) -> None:
    try:
        asyncio.run(schedule_cmd(hour, minute))
    except Exception as e:
        print_error(f"Schedule failed: {e}")
        raise typer.Exit(code=1)
    finally:
        close()


def main() -> None:
    try:
        app()
    except SystemExit:
        raise
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        print_error(
            "If this persists, please report at https://github.com/anomalyco/opencode/issues"
        )
        sys.exit(1)
