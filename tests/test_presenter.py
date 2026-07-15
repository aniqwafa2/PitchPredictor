import pytest

from src.ui.presenter import format_prediction


def test_format_prediction_keep(capsys: pytest.CaptureFixture[str]) -> None:
    rec = {
        "action": "KEEP",
        "reason": "Solid upgrade potential",
        "score": 82,
        "probability": 0.75,
    }
    format_prediction("Test Player", rec)
    captured = capsys.readouterr()
    assert "Test Player" in captured.out
    assert "82" in captured.out
    assert "KEEP" in captured.out


def test_format_prediction_evaluate(capsys: pytest.CaptureFixture[str]) -> None:
    rec = {
        "action": "EVALUATE",
        "reason": "Needs more data",
        "score": 50,
        "probability": 0.4,
    }
    format_prediction("Player X", rec)
    captured = capsys.readouterr()
    assert "Player X" in captured.out
    assert "EVALUATE" in captured.out
    assert "Needs more data" in captured.out


def test_format_prediction_fuse(capsys: pytest.CaptureFixture[str]) -> None:
    rec = {
        "action": "FUSE",
        "reason": "Low potential",
        "potential_score": 30,
        "upgrade_probability": 0.1,
    }
    format_prediction("Low Player", rec)
    captured = capsys.readouterr()
    assert "Low Player" in captured.out
    assert "30" in captured.out


def test_format_prediction_with_full_result(capsys: pytest.CaptureFixture[str]) -> None:
    rec = {"action": "KEEP", "reason": "Great form", "score": 85, "probability": 0.7}
    result = {
        "scores": {
            "form_score": 0.9,
            "performance_score": 0.85,
            "consistency_score": 0.8,
            "sentiment_score": 0.6,
        },
        "efootball_data": {
            "ovr": 95,
            "position": "CF",
            "team": "FC",
            "age": 25,
            "height": "180cm",
            "weight": "70kg",
        },
    }
    format_prediction("Star Player", rec, result=result)
    captured = capsys.readouterr()
    assert "Star Player" in captured.out
    assert "REAL-WORLD DATA" in captured.out
    assert "eFOOTBALL DATA" in captured.out
    assert "PREDICTION" in captured.out
    assert "KEEP" in captured.out
