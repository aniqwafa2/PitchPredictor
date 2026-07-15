import tempfile
from pathlib import Path

import pytest

from src.config import config
from src.core.orchestrator import PredictionOrchestrator
from src.database.connection import close
from src.database.models import init_db
from src.database.repository import PlayerRepo, PredictionRepo, SeasonStatsRepo

_counter = 0


@pytest.fixture(autouse=True)
def setup_db():
    global _counter
    _counter += 1
    db_path = Path(tempfile.gettempdir()) / f"test_orch_{_counter}.sqlite"
    config.DATABASE_PATH = db_path
    close()
    init_db()
    yield
    close()
    if db_path.exists():
        db_path.unlink()


def seed_player() -> int:
    return PlayerRepo().upsert("Test Player", "test-player", "FWD", "test-fc", "Test League")


def test_predict_and_recommend_with_data():
    pid = seed_player()
    SeasonStatsRepo().upsert(
        player_id=pid,
        competition="Lge",
        matches=15,
        goals=10,
        assists=5,
        minutes=1350,
        rating=8,
        shots=30,
        shots_on_target=18,
        passes=500,
        passes_accuracy=400,
        tackles=15,
        interceptions=10,
        dribbles=12,
        key_passes=20,
    )
    orch = PredictionOrchestrator()
    result = orch.predict_and_recommend(pid)
    assert result is not None
    rec, scores, ef = result
    assert rec["action"] in ("KEEP", "EVALUATE", "WATCH", "FUSE")
    assert 0 <= rec["score"] <= 100
    assert 0 <= rec["probability"] <= 1
    assert "form_score" in scores
    assert "performance_score" in scores
    assert ef is None  # no efootball data saved in test

    saved = PredictionRepo().latest_for_player(pid)
    assert saved is not None
    assert saved["recommendation"] == rec["action"]


def test_predict_and_recommend_no_data():
    pid = seed_player()
    orch = PredictionOrchestrator()
    result = orch.predict_and_recommend(pid)
    assert result is not None
    rec, scores, ef = result
    assert rec["action"] in ("KEEP", "EVALUATE", "WATCH", "FUSE")
    assert "form_score" in scores
    assert ef is None


def test_predict_guest():
    scores = {
        "potential_score": 80.0,
        "upgrade_probability": 0.7,
        "form_score": 0.8,
        "performance_score": 0.7,
        "sentiment_score": 0.6,
        "consistency_score": 0.5,
    }
    orch = PredictionOrchestrator()
    rec = orch.predict_guest(scores)
    assert rec["action"] == "KEEP"


def test_predict_all():
    seed_player()
    orch = PredictionOrchestrator()
    results = orch.predict_all()
    assert len(results) >= 1
    assert results[0]["name"] == "Test Player"
    assert results[0]["action"] in ("KEEP", "EVALUATE", "WATCH", "FUSE", "INSUFFICIENT_DATA")


def test_predict_all_empty():
    orch = PredictionOrchestrator()
    results = orch.predict_all()
    assert results == []
