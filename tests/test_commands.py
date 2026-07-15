import tempfile
from pathlib import Path

import pytest

from src.config import config
from src.database.connection import close
from src.database.models import init_db
from src.database.repository import PlayerRepo, SeasonStatsRepo

_counter = 0


@pytest.fixture(autouse=True)
def setup_db():
    global _counter
    _counter += 1
    db_path = Path(tempfile.gettempdir()) / f"test_cmd_{_counter}.sqlite"
    config.DATABASE_PATH = db_path
    close()
    init_db()
    yield
    close()
    if db_path.exists():
        db_path.unlink()


def seed_player() -> int:
    return PlayerRepo().upsert("Test Player", "test-player", "FWD", "test-fc", "Test League")


def test_predict_all_cmd_empty(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.predict import predict_all_cmd

    init_db()
    predict_all_cmd()
    captured = capsys.readouterr()
    assert captured.out == ""


def test_predict_all_cmd_with_player(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.predict import predict_all_cmd

    init_db()
    seed_player()
    predict_all_cmd()
    captured = capsys.readouterr()
    assert "Test Player" in captured.out


def test_predict_cmd_with_data(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.predict import predict_cmd

    init_db()
    pid = seed_player()
    SeasonStatsRepo().upsert(
        player_id=pid,
        competition="Lge",
        matches=10,
        goals=5,
        assists=3,
        minutes=900,
        rating=7,
        shots=20,
        shots_on_target=12,
        passes=300,
        passes_accuracy=250,
        tackles=10,
        interceptions=5,
        dribbles=8,
        key_passes=15,
    )
    predict_cmd(pid)
    captured = capsys.readouterr()
    assert "Test Player" in captured.out
    assert "Potential Score" in captured.out


def test_track_cmd_success(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.track import track_cmd

    init_db()
    pid = seed_player()
    track_cmd(pid)
    captured = capsys.readouterr()
    assert "Tracked" in captured.out
    assert "Test Player" in captured.out


def test_track_cmd_nonexistent(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.track import track_cmd

    init_db()
    track_cmd(9999)
    captured = capsys.readouterr()
    assert "not found" in captured.out


def test_player_list_cmd_empty(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.player import list_cmd

    init_db()
    list_cmd()
    captured = capsys.readouterr()
    assert "No players tracked yet" in captured.out


def test_player_list_cmd_with_players(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.player import list_cmd

    init_db()
    seed_player()
    list_cmd()
    captured = capsys.readouterr()
    assert "Test Player" in captured.out


def test_roster_cmd_empty(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.roster import roster_cmd

    init_db()
    roster_cmd()
    captured = capsys.readouterr()
    assert "No players in your roster" in captured.out


def test_roster_cmd_with_tracked(capsys: pytest.CaptureFixture[str]) -> None:
    from src.database.repository import MyPlayersRepo, PredictionRepo
    from src.ui.commands.roster import roster_cmd

    init_db()
    pid = seed_player()
    MyPlayersRepo().add(pid)
    PredictionRepo().save(pid, 75.0, 0.65, "KEEP")
    roster_cmd()
    captured = capsys.readouterr()
    assert "Test Player" in captured.out


def test_init_cmd(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.init import init_cmd

    init_cmd()
    captured = capsys.readouterr()
    assert "Database initialized" in captured.out


def test_remove_cmd_nonexistent(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.remove import remove_cmd

    init_db()
    remove_cmd(9999)
    captured = capsys.readouterr()
    assert "not found" in captured.out


def test_remove_cmd_success(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.commands.remove import remove_cmd

    init_db()
    pid = seed_player()
    remove_cmd(pid, force=True)
    captured = capsys.readouterr()
    assert "Removed" in captured.out
    assert "Test Player" in captured.out
    assert PlayerRepo().find_by_id(pid) is None
