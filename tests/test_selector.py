from unittest.mock import patch

from src.ui.selector import AUTO_SELECT_THRESHOLD, select_from_api, select_from_resolved


class _MockSearchResult:
    def __init__(
        self,
        name: str,
        slug: str = "",
        team: str | None = None,
        position: str | None = None,
        nationality: str | None = None,
        competition: str | None = None,
        confidence: float = 0.0,
    ) -> None:
        self.name = name
        self.slug = slug
        self.team = team
        self.position = position
        self.nationality = nationality
        self.competition = competition
        self.confidence = confidence


class _MockResolvedPlayer:
    def __init__(
        self,
        name: str,
        team: str | None = None,
        position: str | None = None,
        nationality: str | None = None,
        source: str = "test",
        confidence: float = 0.0,
    ) -> None:
        self.name = name
        self.team = team
        self.position = position
        self.nationality = nationality
        self.source = source
        self.confidence = confidence


def test_select_from_api_single_high_confidence():
    results = [_MockSearchResult("Cristiano Ronaldo", team="Al-Nassr", confidence=0.95)]
    selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Cristiano Ronaldo"


def test_select_from_api_single_low_confidence():
    results = [_MockSearchResult("Unknown Player", confidence=0.5)]
    selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Unknown Player"


def test_select_from_api_empty():
    assert select_from_api([]) is None


def test_select_from_api_auto_select():
    results = [
        _MockSearchResult("Top Match", confidence=0.85),
        _MockSearchResult("Lower Match", confidence=0.4),
    ]
    selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Top Match"


def test_select_from_api_interactive_select():
    results = [
        _MockSearchResult("Player A", confidence=0.5),
        _MockSearchResult("Player B", confidence=0.45),
    ]
    with patch("builtins.input", return_value="0"):
        selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Player A"


def test_select_from_api_interactive_second():
    results = [
        _MockSearchResult("Player A", confidence=0.5),
        _MockSearchResult("Player B", confidence=0.45),
    ]
    with patch("builtins.input", return_value="1"):
        selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Player B"


def test_select_from_api_interactive_cancel():
    results = [
        _MockSearchResult("Player A", confidence=0.5),
        _MockSearchResult("Player B", confidence=0.45),
    ]
    with patch("builtins.input", return_value="q"):
        selected = select_from_api(results)
    assert selected is None


def test_select_from_api_interactive_invalid():
    results = [
        _MockSearchResult("Player A", confidence=0.4),
        _MockSearchResult("Player B", confidence=0.35),
    ]
    with patch("builtins.input", return_value="99"):
        selected = select_from_api(results)
    assert selected is None


def test_select_from_api_single_auto_selects():
    results = [_MockSearchResult("Auto Select", confidence=0.5)]
    selected = select_from_api(results)
    assert selected is not None
    assert selected.name == "Auto Select"


def test_select_from_resolved_single_high():
    results = [_MockResolvedPlayer("Ronaldo", confidence=0.9)]
    selected = select_from_resolved(results)
    assert selected is not None
    assert selected.name == "Ronaldo"


def test_select_from_resolved_empty():
    assert select_from_resolved([]) is None


def test_select_from_resolved_auto_select():
    results = [
        _MockResolvedPlayer("Best Match", confidence=0.85),
        _MockResolvedPlayer("Worse Match", confidence=0.3),
    ]
    selected = select_from_resolved(results)
    assert selected is not None
    assert selected.name == "Best Match"


def test_select_from_resolved_interactive():
    results = [
        _MockResolvedPlayer("Choice A", confidence=0.5),
        _MockResolvedPlayer("Choice B", confidence=0.45),
    ]
    with patch("builtins.input", return_value="1"):
        selected = select_from_resolved(results)
    assert selected is not None
    assert selected.name == "Choice B"


def test_select_from_resolved_interactive_cancel():
    results = [
        _MockResolvedPlayer("Choice A", confidence=0.5),
        _MockResolvedPlayer("Choice B", confidence=0.45),
    ]
    with patch("builtins.input", return_value="q"):
        selected = select_from_resolved(results)
    assert selected is None


def test_auto_select_threshold_consistency():
    assert AUTO_SELECT_THRESHOLD == 0.7
