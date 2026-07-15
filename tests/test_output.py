import pytest

from src.ui.output import (
    print_error,
    print_info,
    print_recommendation,
    print_result,
    print_success,
    print_table,
    print_warning,
    set_json_mode,
)


def test_print_info(capsys: pytest.CaptureFixture[str]) -> None:
    print_info("Hello")
    captured = capsys.readouterr()
    assert "Hello" in captured.out


def test_print_success(capsys: pytest.CaptureFixture[str]) -> None:
    print_success("Done")
    captured = capsys.readouterr()
    assert "Done" in captured.out


def test_print_warning(capsys: pytest.CaptureFixture[str]) -> None:
    print_warning("Warning")
    captured = capsys.readouterr()
    assert "Warning" in captured.out


def test_print_error(capsys: pytest.CaptureFixture[str]) -> None:
    print_error("Error")
    captured = capsys.readouterr()
    assert "Error" in captured.out


def test_print_table(capsys: pytest.CaptureFixture[str]) -> None:
    print_table(["Col1", "Col2"], [["a", "b"], ["c", "d"]])
    captured = capsys.readouterr()
    assert "Col1" in captured.out
    assert "a" in captured.out


def test_print_recommendation(capsys: pytest.CaptureFixture[str]) -> None:
    print_recommendation("KEEP", "Solid upgrade potential")
    captured = capsys.readouterr()
    assert "KEEP" in captured.out
    assert "Solid upgrade potential" in captured.out


def test_print_result(capsys: pytest.CaptureFixture[str]) -> None:
    print_result("Test Player", 75.0, 0.6, "KEEP", "Good potential")
    captured = capsys.readouterr()
    assert "Test Player" in captured.out
    assert "75.0" in captured.out
    assert "KEEP" in captured.out


def test_json_mode_suppresses_output(capsys: pytest.CaptureFixture[str]) -> None:
    set_json_mode(True)
    print_info("Should not appear")
    print_warning("Neither should this")
    captured = capsys.readouterr()
    assert captured.out == ""
    set_json_mode(False)


def test_json_mode_for_recommendation(capsys: pytest.CaptureFixture[str]) -> None:
    set_json_mode(True)
    print_recommendation("FUSE", "Low potential")
    captured = capsys.readouterr()
    assert "FUSE" in captured.out
    assert "action" in captured.out
    set_json_mode(False)


def test_json_mode_for_result(capsys: pytest.CaptureFixture[str]) -> None:
    set_json_mode(True)
    print_result("P", 50.0, 0.3, "EVALUATE", "Needs more data")
    captured = capsys.readouterr()
    assert "EVALUATE" in captured.out
    set_json_mode(False)


def test_print_table_json_mode(capsys: pytest.CaptureFixture[str]) -> None:
    set_json_mode(True)
    print_table(["A", "B"], [["1", "2"]])
    captured = capsys.readouterr()
    assert captured.out == ""
    set_json_mode(False)
