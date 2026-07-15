import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.config import config
from src.database.connection import close
from src.database.models import init_db
from src.database.repository import (
    MatchAppearanceRepo,
    MyPlayersRepo,
    PlayerRepo,
    PredictionRepo,
    SeasonStatsRepo,
    SentimentRepo,
)
from src.engine.calculator import CalculatorEngine
from src.recommendation.engine import RecommendationEngine

_counter = 0


@pytest.fixture(autouse=True)
def setup_db():
    global _counter
    _counter += 1
    db_path = Path(tempfile.gettempdir()) / f"test_pitchpredictor_{_counter}.sqlite"
    config.DATABASE_PATH = db_path
    close()
    init_db()
    yield
    close()
    if db_path.exists():
        db_path.unlink()


def seed_player() -> int:
    return PlayerRepo().upsert("Test Player", "test-player", "FWD", "test-fc", "Test League")


def test_player_repo_upsert_and_find():
    pid = seed_player()
    p = PlayerRepo().find_by_id(pid)
    assert p is not None
    assert p["name"] == "Test Player"
    assert p["slug"] == "test-player"
    assert p["position"] == "FWD"


def test_player_repo_list():
    PlayerRepo().upsert("Player A", "player-a")
    PlayerRepo().upsert("Player B", "player-b")
    players = PlayerRepo().list_all()
    assert len(players) == 2


def test_player_repo_find_by_name():
    PlayerRepo().upsert("Lionel Messi", "lionel-messi")
    results = PlayerRepo().find_by_name("Messi")
    assert len(results) >= 1


def test_player_repo_delete():
    pid = seed_player()
    assert PlayerRepo().delete(pid)
    assert PlayerRepo().find_by_id(pid) is None


def test_player_repo_delete_with_dependencies():
    pid = seed_player()
    SeasonStatsRepo().upsert(pid, competition="Cup", matches=1, goals=0, assists=0, minutes=90)
    from src.database.repository import MyPlayersRepo

    MyPlayersRepo().add(pid)
    from src.database.connection import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT INTO predictions (player_id, potential_score, upgrade_probability, recommendation)"
        " VALUES (?, 0, 0, 'KEEP')",
        (pid,),
    )
    conn.execute(
        "INSERT INTO match_appearances (player_id, match_date, opponent)"
        " VALUES (?, '2024-01-01', 'Opponent')",
        (pid,),
    )
    conn.commit()
    assert PlayerRepo().delete_with_dependencies(pid)
    assert PlayerRepo().find_by_id(pid) is None
    cur = conn.execute("SELECT COUNT(*) FROM player_season_stats WHERE player_id = ?", (pid,))
    assert cur.fetchone()[0] == 0
    cur = conn.execute("SELECT COUNT(*) FROM my_players WHERE player_id = ?", (pid,))
    assert cur.fetchone()[0] == 0
    cur = conn.execute("SELECT COUNT(*) FROM predictions WHERE player_id = ?", (pid,))
    assert cur.fetchone()[0] == 0
    cur = conn.execute("SELECT COUNT(*) FROM match_appearances WHERE player_id = ?", (pid,))
    assert cur.fetchone()[0] == 0


def test_season_stats_upsert_and_get():
    pid = seed_player()
    stats_repo = SeasonStatsRepo()
    stats_repo.upsert(
        pid,
        competition="Test League",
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
        yellow_cards=1,
        red_cards=0,
    )
    stats = stats_repo.get_latest(pid)
    assert stats is not None
    assert stats["matches"] == 10
    assert stats["goals"] == 5


def test_match_appearance_bulk_upsert_and_recent():
    pid = seed_player()
    match_repo = MatchAppearanceRepo()
    matches = [
        {
            "match_date": "2026-07-10",
            "competition": "Test League",
            "opponent": "Team A",
            "is_home": True,
            "home_score": 2,
            "away_score": 1,
            "minutes_played": 90,
            "goals": 1,
            "assists": 0,
            "started": True,
            "match_slug": "test-vs-team-a",
        },
        {
            "match_date": "2026-07-05",
            "competition": "Test Cup",
            "opponent": "Team B",
            "is_home": False,
            "home_score": 0,
            "away_score": 3,
            "minutes_played": 45,
            "goals": 0,
            "assists": 1,
            "started": False,
            "match_slug": "test-vs-team-b",
        },
    ]
    match_repo.bulk_upsert(pid, matches)
    recent = match_repo.recent(pid, limit=5)
    assert len(recent) == 2
    assert recent[0]["goals"] == 1


def test_my_players_add_list_remove():
    pid = seed_player()
    mp_repo = MyPlayersRepo()
    mp_id = mp_repo.add(pid)
    assert mp_id > 0

    items = mp_repo.list_all()
    assert len(items) >= 1
    assert items[0]["player_id"] == pid

    assert mp_repo.remove(pid)
    assert len(mp_repo.list_all()) == 0


def test_prediction_save_and_latest():
    pid = seed_player()
    pred_repo = PredictionRepo()
    pred_repo.save(
        pid,
        75.0,
        0.8,
        "KEEP",
        form_score=0.7,
        performance_score=0.6,
        sentiment_score=0.5,
        consistency_score=0.4,
    )
    latest = pred_repo.latest_for_player(pid)
    assert latest is not None
    assert latest["recommendation"] == "KEEP"
    assert latest["potential_score"] == 75.0


def test_sentiment_save_and_average():
    pid = seed_player()
    sent_repo = SentimentRepo()
    sent_repo.save(pid, "Test", "Great player!", 0.5)
    sent_repo.save(pid, "Test", "Bad game", -0.3)
    avg = sent_repo.average_polarity(pid)
    assert abs(avg - 0.1) < 0.01


def test_calculator_no_data():
    pid = seed_player()
    calc = CalculatorEngine()
    scores = calc.calculate(pid)
    assert scores is not None
    assert 0 <= scores["potential_score"] <= 100
    assert 0 <= scores["upgrade_probability"] <= 1


def test_recommendation_keep():
    rec = RecommendationEngine().evaluate({"potential_score": 85, "upgrade_probability": 0.75})
    assert rec["action"] == "KEEP"
    assert rec["z_score"] == 0.0


def test_recommendation_evaluate():
    rec = RecommendationEngine().evaluate({"potential_score": 55, "upgrade_probability": 0.25})
    assert rec["action"] == "EVALUATE"


def test_recommendation_fuse():
    rec = RecommendationEngine().evaluate({"potential_score": 20, "upgrade_probability": 0.15})
    assert rec["action"] == "FUSE"


def test_prediction_repo_get_recent():
    pid = seed_player()
    pred_repo = PredictionRepo()
    pred_repo.save(pid, 50.0, 0.3, "EVALUATE")
    pred_repo.save(pid, 60.0, 0.4, "EVALUATE")
    recent = pred_repo.get_recent(pid, limit=5)
    assert len(recent) == 2
    assert {r["potential_score"] for r in recent} == {50.0, 60.0}


def test_adaptive_recommendation_uptrend():
    pid = seed_player()
    pred_repo = PredictionRepo()
    for s in [48, 52, 45, 50, 55]:
        pred_repo.save(pid, float(s), 0.3, "EVALUATE")
    rec = RecommendationEngine().evaluate(
        {"potential_score": 75, "upgrade_probability": 0.65},
        player_id=pid,
    )
    assert rec["action"] == "KEEP"
    assert rec["z_score"] > 0
    assert "uptrend" in rec["reason"]


def test_adaptive_recommendation_downtrend():
    pid = seed_player()
    pred_repo = PredictionRepo()
    for s in [78, 80, 76, 79, 77]:
        pred_repo.save(pid, float(s), 0.7, "KEEP")
    rec = RecommendationEngine().evaluate(
        {"potential_score": 35, "upgrade_probability": 0.15},
        player_id=pid,
    )
    assert rec["action"] == "FUSE"
    assert rec["z_score"] < 0
    assert "downtrend" in rec["reason"]


def test_feature_engine_no_data():
    from src.engine.features import FeatureEngine

    pid = seed_player()
    fe = FeatureEngine()
    features = fe.extract(pid)
    assert len(features) == 11
    assert all(f == 0.0 for f in features[:7])
    assert all(isinstance(f, (float, int)) for f in features)
    assert features[10] == pytest.approx(0.56, rel=0.01)  # reputation for test-fc/Test League


# ── Phase 7: Mocked API tests ──────────────────────────────────────


@pytest.mark.asyncio
async def test_sync_player_with_mocked_api():
    """Verify sync_player stores stats and matches when API is mocked."""
    from unittest.mock import AsyncMock

    from src.data_sync.api_client import PlayerInfo, PlayerStats, SportScoreClient
    from src.data_sync.scheduler import sync_player

    pid = seed_player()
    mock_info = PlayerInfo(
        name="Mock Player",
        slug="mock-player",
        position="MID",
        team="mock-fc",
        competition="Mock League",
        nationality="Mockland",
    )
    mock_stats = PlayerStats(
        matches=15,
        goals=7,
        assists=4,
        minutes=1350,
        rating=7,
        shots=25,
        shots_on_target=14,
        passes=400,
        passes_accuracy=340,
        tackles=12,
        interceptions=8,
        dribbles=10,
        key_passes=18,
    )
    mock_matches = [
        {
            "match_date": "2026-07-10",
            "competition": "Mock League",
            "opponent": "Team A",
            "is_home": True,
            "home_score": 2,
            "away_score": 1,
            "minutes_played": 90,
            "goals": 0,
            "assists": 1,
            "started": True,
            "match_slug": "mock-vs-team-a",
        },
    ]

    async def fake_get_player(*args: object, **kwargs: object) -> tuple[PlayerInfo, PlayerStats]:
        return mock_info, mock_stats

    async def fake_get_recent_matches(*args: object, **kwargs: object) -> list[dict]:
        return mock_matches

    api = SportScoreClient.__new__(SportScoreClient)
    api.get_player = AsyncMock(side_effect=fake_get_player)
    api.get_player_recent_matches = AsyncMock(side_effect=fake_get_recent_matches)

    result = await sync_player(api, pid, "mock-player", "mock-fc")
    assert result == "mock-fc"

    stats = SeasonStatsRepo().get_latest(pid)
    assert stats is not None
    assert stats["matches"] == 15
    assert stats["goals"] == 7

    matches = MatchAppearanceRepo().recent(pid, limit=5)
    assert len(matches) == 2
    assert matches[0]["goals"] == 0


@pytest.mark.asyncio
async def test_sync_player_api_error_propagates():
    """Verify sync_player propagates ApiError when API is unreachable."""
    from unittest.mock import AsyncMock

    from src.core.exceptions import ApiError
    from src.data_sync.api_client import SportScoreClient
    from src.data_sync.scheduler import sync_player

    pid = seed_player()

    api = SportScoreClient.__new__(SportScoreClient)
    api.get_player = AsyncMock(side_effect=ApiError("API unavailable"))

    with pytest.raises(ApiError):
        await sync_player(api, pid, "mock-player", "mock-fc")


@pytest.mark.asyncio
async def test_fetch_sentiment_network_error():
    """fetch_sentiment raises SentimentError when RSS feed is unreachable."""

    from src.core.exceptions import SentimentError
    from src.data_sync.news_scraper import fetch_sentiment

    pid = seed_player()
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = ConnectionError("Network down")

    with patch("httpx.AsyncClient.get", return_value=mock_response):
        with pytest.raises(SentimentError):
            await fetch_sentiment("Test Player", pid)


@pytest.mark.asyncio
async def test_fetch_sentiment_no_entries():
    """fetch_sentiment returns 0.0 when RSS feed has no entries."""
    from unittest.mock import MagicMock

    from src.data_sync.news_scraper import fetch_sentiment

    pid = seed_player()

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.text = "<rss><channel><item></item></channel></rss>"

    mock_feed = MagicMock()
    mock_feed.entries = []

    with (
        patch("httpx.AsyncClient.get", return_value=mock_response),
        patch("feedparser.parse", return_value=mock_feed),
    ):
        result = await fetch_sentiment("Test Player", pid)
        assert result == 0.0


@pytest.mark.asyncio
async def test_sync_all_partial_failure():
    """sync_all reports 'ERROR' for a player when API fails."""
    from unittest.mock import AsyncMock

    from src.core.exceptions import ApiError
    from src.data_sync.api_client import SportScoreClient
    from src.data_sync.scheduler import sync_all

    PlayerRepo().upsert("Player A", "player-a")
    PlayerRepo().upsert("Player B", "player-b")

    call_count = [0]

    async def get_player_side_effect(*args: object, **kwargs: object) -> object:
        call_count[0] += 1
        if call_count[0] == 1:
            return (MagicMock(), None)
        raise ApiError("fail")

    fake_api = SportScoreClient.__new__(SportScoreClient)
    fake_api.get_player = AsyncMock(side_effect=get_player_side_effect)
    fake_api.get_player_recent_matches = AsyncMock(return_value=[])
    fake_api.close = AsyncMock()

    with (
        patch("src.data_sync.scheduler.SportScoreClient", return_value=fake_api),
        patch("src.data_sync.scheduler.fetch_sentiment", return_value=0.0),
    ):
        results = await sync_all()
        assert len(results) == 2
        assert results[0]["rec"] != "N/A"
        assert "ERROR" in results[1]["rec"]


def test_cmd_player_list_empty(capsys: pytest.CaptureFixture[str]) -> None:
    from src.database.models import init_db
    from src.ui.commands.player import list_cmd

    init_db()
    list_cmd()
    captured = capsys.readouterr()
    assert "No players tracked yet" in captured.out


def test_cmd_track_nonexistent(capsys: pytest.CaptureFixture[str]) -> None:
    from src.database.models import init_db
    from src.ui.commands.track import track_cmd

    init_db()
    track_cmd(9999)
    captured = capsys.readouterr()
    assert "not found" in captured.out


def test_cmd_roster_empty(capsys: pytest.CaptureFixture[str]) -> None:
    from src.database.models import init_db
    from src.ui.commands.roster import roster_cmd

    init_db()
    roster_cmd()
    captured = capsys.readouterr()
    assert "No players in your roster" in captured.out


@pytest.mark.asyncio
async def test_cmd_predict_nonexistent(capsys: pytest.CaptureFixture[str]) -> None:
    from src.database.models import init_db
    from src.ui.commands.predict import predict_cmd

    init_db()
    predict_cmd(9999)
    captured = capsys.readouterr()
    assert "not found" in captured.out


def test_calculator_with_matches():
    """Calculator uses match data for form and consistency scoring."""
    pid = seed_player()
    match_repo = MatchAppearanceRepo()
    stats_repo = SeasonStatsRepo()

    stats_repo.upsert(
        pid,
        competition="Lge",
        matches=20,
        goals=10,
        assists=5,
        minutes=1800,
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

    matches = [
        {
            "match_date": f"2026-07-{10 - i:02d}",
            "competition": "Lge",
            "opponent": f"Team {chr(65 + i)}",
            "is_home": True,
            "home_score": 2,
            "away_score": 1,
            "minutes_played": 90,
            "goals": 1,
            "assists": 0,
            "started": True,
            "match_slug": f"match-{i}",
        }
        for i in range(5)
    ]
    match_repo.bulk_upsert(pid, matches)

    calc = CalculatorEngine()
    scores = calc.calculate(pid)
    assert scores is not None
    assert scores["form_score"] > 0.3
    assert scores["performance_score"] > 0.3
    assert scores["consistency_score"] > 0.5
    assert scores["potential_score"] > 30.0


def test_calculator_consistency_low_matches():
    """Consistency falls back to 0.5 when season exists but <3 matches."""
    pid = seed_player()
    SeasonStatsRepo().upsert(
        pid,
        competition="Lge",
        matches=5,
        goals=2,
        assists=1,
        minutes=450,
        rating=7,
        shots=10,
        shots_on_target=6,
        passes=200,
        passes_accuracy=160,
        tackles=5,
        interceptions=3,
        dribbles=4,
        key_passes=8,
    )
    scores = CalculatorEngine().calculate(pid)
    assert scores is not None
    # form_score when no matches but season exists = rating/10 (0-10 scale)
    assert abs(scores["form_score"] - 7.0 / 10.0) < 0.001
    assert scores["consistency_score"] == 0.5


def test_feature_engine_with_data():
    """FeatureEngine returns features when player has stats and matches."""
    from src.engine.features import FeatureEngine

    pid = seed_player()
    SeasonStatsRepo().upsert(
        pid,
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

    fe = FeatureEngine()
    features = fe.extract(pid)
    assert len(features) == 11
    # features[0] = goals/game = 5/10 = 0.5
    assert features[0] == pytest.approx(0.5)
    # features[1] = assists/game = 3/10 = 0.3
    assert features[1] == pytest.approx(0.3)
    assert all(isinstance(f, (float, int)) for f in features)
    assert features[10] == pytest.approx(0.56, rel=0.01)  # reputation for test-fc/Test League


def test_config_loading():
    """Config loads environment variables with defaults."""
    from src.config import config

    assert 0 <= config.WEIGHT_RECENT_FORM <= 1
    assert 0 <= config.WEIGHT_PERFORMANCE <= 1
    assert 0 <= config.WEIGHT_SENTIMENT <= 1
    assert 0 <= config.WEIGHT_CONSISTENCY <= 1
    assert 0 <= config.SYNC_HOUR <= 23
    assert 0 <= config.SYNC_MINUTE <= 59


def test_my_players_list_with_predictions():
    """MyPlayersRepo.list_with_predictions returns prediction data."""
    pid = seed_player()
    MyPlayersRepo().add(pid)
    PredictionRepo().save(
        pid,
        80.0,
        0.75,
        "KEEP",
        form_score=0.8,
        performance_score=0.7,
        sentiment_score=0.6,
        consistency_score=0.5,
    )

    entries = MyPlayersRepo().list_with_predictions()
    assert len(entries) == 1
    assert entries[0]["player_id"] == pid
    assert entries[0]["recommendation"] == "KEEP"
    assert entries[0]["potential_score"] == 80.0


def test_resolve_national_team_slug():
    from src.data_sync.api_client import resolve_national_team_slug

    assert resolve_national_team_slug(None) is None
    assert resolve_national_team_slug("Spain") == "spain"
    assert resolve_national_team_slug("United States") == "united-states"
    assert resolve_national_team_slug("South Korea") == "south-korea"
    assert resolve_national_team_slug("England") == "england"


def test_resolve_national_team_slug_with_fallback():
    from src.data_sync.api_client import resolve_national_team_slug

    assert resolve_national_team_slug(None, team_slug=None) is None
    assert resolve_national_team_slug(None, team_slug="ac-milan") is None
    assert resolve_national_team_slug(None, team_slug="belgium") == "belgium"
    assert resolve_national_team_slug(None, team_slug="united-states") == "united-states"
    assert resolve_national_team_slug("Brazil", team_slug="belgium") == "brazil"


def test_infer_nationality_from_team():
    from src.data_sync.api_client import infer_nationality_from_team

    assert infer_nationality_from_team(None) is None
    assert infer_nationality_from_team("AC Milan") is None
    assert infer_nationality_from_team("Belgium") == "Belgium"
    assert infer_nationality_from_team("United States") == "United States"
    assert infer_nationality_from_team("england") == "england"


def test_extract_slug():
    from src.data_sync.api_client import SportScoreClient

    assert SportScoreClient._extract_slug("") == ""
    assert SportScoreClient._extract_slug("/football/match/abc-123/") == "abc-123"


def test_recommendation_no_baseline():
    """Recommendation returns z_score=0 when no baseline exists."""
    from src.recommendation.engine import RecommendationEngine

    rec = RecommendationEngine().evaluate(
        {"potential_score": 40, "upgrade_probability": 0.32},
        player_id=None,
    )
    assert rec["action"] == "EVALUATE"
    assert rec["z_score"] == 0.0


def test_recommendation_fuse_low_score():
    """Low score triggers FUSE regardless of baseline."""
    from src.recommendation.engine import RecommendationEngine

    rec = RecommendationEngine().evaluate(
        {"potential_score": 20, "upgrade_probability": 0.15},
    )
    assert rec["action"] == "FUSE"


def test_recommendation_watch():
    """Moderate-low score triggers WATCH."""
    from src.recommendation.engine import RecommendationEngine

    rec = RecommendationEngine().evaluate(
        {"potential_score": 28, "upgrade_probability": 0.2},
    )
    assert rec["action"] == "WATCH"


def test_my_players_remove_nonexistent():
    """Removing a player not in my_players returns False."""
    assert MyPlayersRepo().remove(9999) is False


def test_api_client_close():
    """SportScoreClient.close handles clean and repeated calls."""
    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = None
    # Calling close when no client exists should not error
    import asyncio

    asyncio.run(client.close())
    assert client._client is None


@pytest.mark.asyncio
async def test_api_client_search_network_error():
    """search_player returns empty list on network error."""

    import httpx

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = httpx.AsyncClient()
    with patch.object(client._client, "get", side_effect=httpx.NetworkError("timeout")):
        results = await client.search_player("Test")
        assert results == []
    await client.close()


@pytest.mark.asyncio
async def test_api_client_search_http_error():
    """search_player returns empty list on HTTP error."""

    import httpx

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = httpx.AsyncClient()
    with patch.object(
        client._client,
        "get",
        side_effect=httpx.HTTPStatusError(
            "404",
            request=httpx.Request("GET", "http://x.com"),
            response=httpx.Response(404),
        ),
    ):
        results = await client.search_player("Test")
        assert results == []
    await client.close()


def test_parse_search_results():
    """_parse_search_results returns sorted results by confidence."""
    from src.data_sync.api_client import SportScoreClient

    raw = [
        {"name": "John Doe", "slug": "john-doe", "position": "FWD"},
        {"name": "Jane Doe", "slug": "jane-doe", "team": "FC", "nationality": "US"},
        {},
    ]
    results = SportScoreClient._parse_search_results(raw, "doe")
    assert len(results) == 2
    assert results[0].slug == "john-doe"
    assert results[1].slug == "jane-doe"
    assert 0 < results[0].confidence <= 1.0


@pytest.mark.asyncio
async def test_api_client_search_success():
    """search_player parses results on successful response."""
    from unittest.mock import AsyncMock

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    from unittest.mock import MagicMock

    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = """\
<ul class="sc-search__list">
  <li><a href="/football/player/test-player/somehash/">
    <span class="label">Test Player</span>
    <span class="sub">FC</span>
  </a></li>
</ul>"""
    client._client.get.return_value = mock_response

    results = await client.search_player("Test Player")
    assert len(results) == 1
    assert results[0].name == "Test Player"
    assert results[0].team == "FC"
    await client.close()


# ── Phase 9: Scraper Tests ───────────────────────────────────────────

SAMPLE_PLAYER_PAGE = """\
<html>
<body>
<div class="player-info">
  <span>Age:</span> <span>27</span>
</div>
<div class="player-details">
  <span>Position:</span> <span>Forward</span>
</div>
<div>
  <span>Team:</span> <span>Real Madrid</span>
  <span>League:</span> <span>La Liga</span>
</div>
<table class="season-stats">
  <tr><td>15</td><td>11</td><td>4</td></tr>
</table>
<table class="matches">
  <tr>
    <td>2026-07-10</td><td>La Liga</td><td>FC Barcelona</td><td>90</td><td>2</td><td>1</td>
  </tr>
  <tr>
    <td>2026-07-03</td><td>La Liga</td><td>Athletic Club</td><td>85</td><td>1</td><td>0</td>
  </tr>
  <tr>
    <td>2026-06-26</td><td>UCL</td><td>Bayern Munich</td><td>90</td><td>0</td><td>1</td>
  </tr>
</table>
</body>
</html>"""


@pytest.mark.asyncio
async def test_scrape_player_page_success():
    """scrape_player_page parses HTML and returns structured data."""
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = SAMPLE_PLAYER_PAGE
    client._client.get.return_value = mock_response

    result = await client.scrape_player_page("kylian-mbappe", "somehash")
    assert result is not None
    assert result.get("age") == 27
    assert result.get("position") == "Forward"
    assert result.get("team") == "Real Madrid"
    ss = result.get("season_stats")
    assert isinstance(ss, dict)
    assert ss.get("apps") == 15
    assert ss.get("goals") == 11
    assert ss.get("assists") == 4
    ml = result.get("match_log")
    assert isinstance(ml, list)
    assert len(ml) == 3
    assert ml[0].get("goals") == 2
    assert ml[0].get("minutes_played") == 90
    assert ml[1].get("goals") == 1
    assert ml[2].get("assists") == 1
    await client.close()


@pytest.mark.asyncio
async def test_scrape_player_page_missing_hash():
    """scrape_player_page returns None when hash is missing."""
    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    result = await client.scrape_player_page("kylian-mbappe", None)
    assert result is None


@pytest.mark.asyncio
async def test_scrape_player_page_http_error():
    """scrape_player_page returns None on HTTP error."""
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 404
    client._client.get.return_value = mock_response

    result = await client.scrape_player_page("kylian-mbappe", "somehash")
    assert result is None
    await client.close()


@pytest.mark.asyncio
async def test_scrape_player_page_empty_html():
    """scrape_player_page returns None when HTML has no extractable data."""
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.api_client import SportScoreClient

    client = SportScoreClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "<html><body>No data here</body></html>"
    client._client.get.return_value = mock_response

    result = await client.scrape_player_page("unknown-player", "somehash")
    assert result is None  # empty result returns None
    await client.close()


# ── Phase 8: Guest Mode Tests ────────────────────────────────────────


def test_calculate_from_data_empty():
    from src.engine.calculator import CalculatorEngine

    calc = CalculatorEngine()
    scores = calc.calculate_from_data(None, [], 0.0)
    assert scores is not None
    assert 0 <= scores["potential_score"] <= 100
    assert 0 <= scores["upgrade_probability"] <= 1
    assert scores["form_score"] == 0.5
    assert scores["performance_score"] == 0.5
    assert scores["sentiment_score"] == 0.5
    assert scores["consistency_score"] == 0.5
    assert "reputation_score" in scores


def test_calculate_from_data_with_season_only():
    from src.engine.calculator import (
        CalculatorEngine,
        SeasonStatsData,
    )

    calc = CalculatorEngine()
    season = SeasonStatsData(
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
    scores = calc.calculate_from_data(season, [], 0.0)
    assert scores is not None
    assert scores["performance_score"] > 0.5
    assert scores["form_score"] == round(min(1.0, 8.0 / 10.0), 3)
    assert scores["consistency_score"] == 0.5


def test_calculate_from_data_full():
    from src.engine.calculator import (
        CalculatorEngine,
        MatchAppearanceData,
        SeasonStatsData,
    )

    calc = CalculatorEngine()
    season = SeasonStatsData(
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
    matches = [
        MatchAppearanceData(
            match_date="2026-07-10",
            goals=1,
            started=1,
            match_slug="m1",
        ),
        MatchAppearanceData(
            match_date="2026-07-05",
            goals=0,
            started=1,
            match_slug="m2",
        ),
        MatchAppearanceData(
            match_date="2026-06-30",
            goals=0,
            started=0,
            match_slug="m3",
        ),
    ]
    scores = calc.calculate_from_data(season, matches, 0.5)
    assert scores is not None
    assert scores["form_score"] > 0.5
    assert scores["performance_score"] > 0.5
    assert scores["sentiment_score"] == 0.75
    assert scores["consistency_score"] > 0.3
    assert scores["potential_score"] > 30.0
    assert "reputation_score" in scores


@pytest.mark.asyncio
async def test_guest_analyzer_db_found():
    """GuestAnalyzer returns analysis when player exists in DB."""
    from src.guest.analyzer import GuestAnalyzer

    pid = seed_player()
    SeasonStatsRepo().upsert(
        pid,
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
    analyzer = GuestAnalyzer()
    try:
        result = await analyzer.analyze("Test Player")
    finally:
        await analyzer.close()

    assert result is not None
    assert "error" not in result
    assert result["source"] == "database"
    assert result["player_id"] == pid
    assert "scores" in result
    assert "recommendation" in result


@pytest.mark.asyncio
async def test_guest_analyzer_external_success():
    """GuestAnalyzer returns analysis when player fetched from external API."""
    from unittest.mock import AsyncMock

    from src.data_sync.api_client import (
        PlayerInfo,
        PlayerSearchResult,
        PlayerStats,
        SportScoreClient,
    )
    from src.guest.analyzer import GuestAnalyzer

    mock_api = SportScoreClient.__new__(SportScoreClient)
    mock_api.search_player = AsyncMock(
        return_value=[
            PlayerSearchResult(
                name="Guest Player",
                slug="guest-player",
                team="FC",
                competition="Lge",
                position="MID",
                nationality="Testland",
                confidence=0.95,
            ),
        ]
    )
    mock_api.get_player = AsyncMock(
        return_value=(
            PlayerInfo(
                name="Guest Player",
                slug="guest-player",
                position="MID",
                team="FC",
                competition="Lge",
                nationality="Testland",
            ),
            PlayerStats(
                matches=10,
                goals=4,
                assists=2,
                minutes=900,
                rating=7,
                shots=15,
                shots_on_target=8,
                passes=300,
                passes_accuracy=250,
                tackles=8,
                interceptions=5,
                dribbles=6,
                key_passes=10,
            ),
        )
    )
    mock_api.get_player_recent_matches = AsyncMock(
        return_value=[
            {
                "match_date": "2026-07-10",
                "competition": "Lge",
                "opponent": "Team A",
                "is_home": True,
                "home_score": 2,
                "away_score": 1,
                "minutes_played": 90,
                "goals": 1,
                "assists": 0,
                "started": True,
                "match_slug": "guest-vs-a",
            },
        ]
    )
    mock_api.close = AsyncMock()
    mock_api._rate_limit = AsyncMock()

    mock_pesdb = AsyncMock()
    mock_pesdb.get_player_data = AsyncMock(return_value=None)
    mock_pesdb.close = AsyncMock()

    analyzer = GuestAnalyzer(api=mock_api, pesdb=mock_pesdb)
    with patch("builtins.input", return_value="y"):
        result = await analyzer.analyze("Guest Player")
    await analyzer.close()

    assert result is not None
    assert "error" not in result
    assert result["source"] == "external"
    assert result["player_id"] is None
    assert result["scores"] is not None
    assert result["recommendation"]["action"] in ("KEEP", "EVALUATE", "WATCH", "FUSE")


@pytest.mark.asyncio
async def test_guest_analyzer_external_scraper_fallback():
    """GuestAnalyzer falls back to scraper when API returns null stats."""
    from unittest.mock import AsyncMock

    from src.data_sync.api_client import (
        PlayerInfo,
        PlayerSearchResult,
        SportScoreClient,
    )
    from src.guest.analyzer import GuestAnalyzer

    mock_api = SportScoreClient.__new__(SportScoreClient)
    mock_api.search_player = AsyncMock(
        return_value=[
            PlayerSearchResult(
                name="Scraped Player",
                slug="scraped-player",
                team="FC",
                competition="Lge",
                position="FWD",
                nationality="Testland",
                confidence=0.95,
                hash="somehash",
            ),
        ]
    )
    mock_api.get_player = AsyncMock(
        return_value=(
            PlayerInfo(
                name="Scraped Player",
                slug="scraped-player",
                position="FWD",
                team="FC",
                competition="Lge",
                nationality="Testland",
                hash="somehash",
            ),
            None,
        )
    )
    mock_api.get_player_recent_matches = AsyncMock(return_value=[])
    mock_api.scrape_player_page = AsyncMock(
        return_value={
            "age": 25,
            "season_stats": {"apps": 12, "goals": 8, "assists": 3},
            "match_log": [
                {
                    "match_date": "2026-07-10",
                    "competition": "Lge",
                    "opponent": "Team A",
                    "minutes_played": 90,
                    "goals": 2,
                    "assists": 0,
                    "started": 1,
                },
            ],
        }
    )
    mock_api.close = AsyncMock()
    mock_api._rate_limit = AsyncMock()

    mock_pesdb = AsyncMock()
    mock_pesdb.get_player_data = AsyncMock(return_value=None)
    mock_pesdb.close = AsyncMock()

    analyzer = GuestAnalyzer(api=mock_api, pesdb=mock_pesdb)
    with patch("builtins.input", return_value="y"):
        result = await analyzer.analyze("Scraped Player")
    await analyzer.close()

    assert result is not None
    assert "error" not in result
    assert result["source"] == "external"
    assert result["season_stats"] is not None
    assert result["season_stats"].matches == 12
    assert result["season_stats"].goals == 8
    assert result["scores"] is not None
    assert "reputation_score" in result["scores"]


@pytest.mark.asyncio
async def test_guest_analyzer_external_not_found():
    """GuestAnalyzer returns error when player not found in external sources."""
    from unittest.mock import AsyncMock

    from src.data_sync.api_client import SportScoreClient
    from src.guest.analyzer import GuestAnalyzer

    mock_api = SportScoreClient.__new__(SportScoreClient)
    mock_api.search_player = AsyncMock(return_value=[])
    mock_api.close = AsyncMock()
    mock_api._rate_limit = AsyncMock()

    analyzer = GuestAnalyzer(api=mock_api)
    with patch("builtins.input", return_value="y"):
        result = await analyzer.analyze("Nonexistent Player")
    await analyzer.close()

    assert "error" in result


@pytest.mark.asyncio
async def test_guest_analyzer_api_error():
    """GuestAnalyzer returns error when external API fails."""
    from unittest.mock import AsyncMock

    from src.core.exceptions import ApiError
    from src.data_sync.api_client import SportScoreClient
    from src.guest.analyzer import GuestAnalyzer

    mock_api = SportScoreClient.__new__(SportScoreClient)
    mock_api.search_player = AsyncMock(side_effect=ApiError("API unavailable"))
    mock_api.close = AsyncMock()
    mock_api._rate_limit = AsyncMock()

    analyzer = GuestAnalyzer(api=mock_api)
    with patch("builtins.input", return_value="y"):
        result = await analyzer.analyze("Error Player")
    await analyzer.close()

    assert "error" in result


def test_guest_analyzer_save_external():
    """GuestAnalyzer.save_to_collection persists externally fetched player."""
    from src.data_sync.api_client import PlayerInfo
    from src.guest.analyzer import GuestAnalyzer

    info = PlayerInfo(
        name="Save Test",
        slug="save-test",
        position="FWD",
        team="save-fc",
        competition="Save League",
        nationality="Saveland",
    )
    scores = {
        "potential_score": 75.0,
        "upgrade_probability": 0.65,
        "form_score": 0.7,
        "performance_score": 0.6,
        "sentiment_score": 0.5,
        "consistency_score": 0.4,
        "reputation_score": 0.56,
    }
    rec = {"action": "KEEP", "reason": "Solid upgrade potential"}
    result = {
        "source": "external",
        "player_info": info,
        "season_stats": None,
        "match_appearances": [],
        "scores": scores,
        "recommendation": rec,
    }

    pid = GuestAnalyzer.save_to_collection(result)
    assert pid is not None and pid > 0

    p = PlayerRepo().find_by_id(pid)
    assert p is not None
    assert p["name"] == "Save Test"

    entries = MyPlayersRepo().list_all()
    assert any(e["player_id"] == pid for e in entries)

    pred = PredictionRepo().latest_for_player(pid)
    assert pred is not None
    assert pred["recommendation"] == "KEEP"
    assert pred["potential_score"] == 75.0


# ── Phase 9: PlayerResolver & Search Tests ──────────────────────────


def test_search_fuzzy_exact_match():
    pid = seed_player()
    results = PlayerRepo().search_fuzzy("Test Player")
    assert any(r["id"] == pid for r in results)
    assert all(r["confidence"] >= 0.4 for r in results)


def test_search_fuzzy_partial_match():
    PlayerRepo().upsert("Cristiano Ronaldo", "cristiano-ronaldo")
    PlayerRepo().upsert("Ronaldo Nazário", "ronaldo-nazario")
    results = PlayerRepo().search_fuzzy("ronaldo")
    assert len(results) >= 2
    assert results[0]["confidence"] >= results[1]["confidence"]


def test_search_fuzzy_no_match():
    results = PlayerRepo().search_fuzzy("xyznonexistent12345", threshold=0.6)
    assert len(results) == 0


def test_search_fuzzy_low_threshold():
    PlayerRepo().upsert("Lionel Messi", "lionel-messi")
    results = PlayerRepo().search_fuzzy("messi", threshold=0.0)
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_sportsdb_client_search_success():
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.sportsdb_client import SportsDBClient

    client = SportsDBClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "player": [
            {
                "idPlayer": "34146304",
                "strPlayer": "Cristiano Ronaldo",
                "strTeam": "Al-Nassr",
                "strPosition": "Centre-Forward",
                "strNationality": "Portugal",
            },
        ]
    }
    client._client.get.return_value = mock_response

    results = await client.search_player("Ronaldo")
    assert len(results) == 1
    assert results[0].name == "Cristiano Ronaldo"
    assert results[0].team == "Al-Nassr"
    assert results[0].position == "Centre-Forward"
    assert results[0].nationality == "Portugal"
    await client.close()


@pytest.mark.asyncio
async def test_sportsdb_client_search_empty():
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.sportsdb_client import SportsDBClient

    client = SportsDBClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"player": []}
    client._client.get.return_value = mock_response

    results = await client.search_player("Nonexistent")
    assert len(results) == 0
    await client.close()


@pytest.mark.asyncio
async def test_sportsdb_client_search_network_error():

    import httpx

    from src.data_sync.sportsdb_client import SportsDBClient

    client = SportsDBClient()
    client._client = httpx.AsyncClient()
    with patch.object(client._client, "get", side_effect=httpx.NetworkError("timeout")):
        results = await client.search_player("Test")
        assert results == []
    await client.close()


@pytest.mark.asyncio
async def test_wikipedia_client_search_success():
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.wikipedia_client import WikipediaClient

    client = WikipediaClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "query": {
            "search": [
                {
                    "ns": 0,
                    "title": "Cristiano Ronaldo",
                    "pageid": 623737,
                    "size": 100000,
                    "wordcount": 25000,
                    "snippet": (
                        'Cristiano <span class="searchmatch">Ronaldo</span>'
                        ' is a Portuguese professional <span class="searchmatch">footballer</span>'
                        " who plays as a forward for Al-Nassr"
                    ),
                    "timestamp": "2026-07-14T02:40:29Z",
                },
            ]
        }
    }
    client._client.get.return_value = mock_response

    results = await client.search_player("Ronaldo")
    assert len(results) == 1
    assert results[0].title == "Cristiano Ronaldo"
    assert results[0].position == "Forward"
    assert results[0].team == "Al-Nassr"
    assert results[0].nationality == "Portuguese"
    await client.close()


@pytest.mark.asyncio
async def test_wikipedia_client_search_empty():
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.wikipedia_client import WikipediaClient

    client = WikipediaClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"query": {"search": []}}
    client._client.get.return_value = mock_response

    results = await client.search_player("Nonexistent")
    assert len(results) == 0
    await client.close()


@pytest.mark.asyncio
async def test_wikipedia_client_filters_disambiguation():
    from unittest.mock import AsyncMock, MagicMock

    from src.data_sync.wikipedia_client import WikipediaClient

    client = WikipediaClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "query": {
            "search": [
                {
                    "title": "Ronaldo (disambiguation)",
                    "pageid": 1,
                    "size": 500,
                    "wordcount": 100,
                    "snippet": "Ronaldo may refer to a footballer",
                    "timestamp": "2026-01-01T00:00:00Z",
                },
                {
                    "title": "Cristiano Ronaldo",
                    "pageid": 2,
                    "size": 100000,
                    "wordcount": 25000,
                    "snippet": ("Portuguese professional footballer who plays as a forward"),
                    "timestamp": "2026-07-14T02:40:29Z",
                },
            ]
        }
    }
    client._client.get.return_value = mock_response

    results = await client.search_player("Ronaldo")
    assert len(results) == 1
    assert results[0].title == "Cristiano Ronaldo"
    await client.close()


def test_wikipedia_parse_snippet():
    from src.data_sync.wikipedia_client import WikipediaClient

    nat, pos, team = WikipediaClient._parse_snippet(
        "Portuguese professional footballer who plays as a forward for Al-Nassr"
    )
    assert nat == "Portuguese"
    assert pos == "Forward"
    assert team == "Al-Nassr"


def test_wikipedia_parse_snippet_minimal():
    from src.data_sync.wikipedia_client import WikipediaClient

    nat, pos, team = WikipediaClient._parse_snippet("Brazilian former professional footballer")
    assert nat == "Brazilian"
    assert pos is None
    assert team is None


@pytest.mark.asyncio
async def test_player_resolver_resolve_local_only():
    from src.resolver import PlayerResolver

    pid = seed_player()
    PlayerRepo().update_team_and_league(pid, "test-fc", "Test League")

    resolver = PlayerResolver()
    try:
        result = await resolver.resolve("Test Player")
    finally:
        await resolver.close()

    assert result is not None
    assert result.name == "Test Player"
    assert result.source == "local"


@pytest.mark.asyncio
async def test_player_resolver_resolve_no_match():
    from src.resolver import PlayerResolver

    resolver = PlayerResolver()
    try:
        result = await resolver.resolve("xyznonexistent12345")
    finally:
        await resolver.close()

    assert result is None


@pytest.mark.asyncio
async def test_player_resolver_merge_prioritizes_higher_confidence():
    from src.resolver import PlayerResolver, ResolvedPlayer

    resolver = PlayerResolver()
    local = [
        {
            "name": "Player A",
            "team": "FC",
            "position": "FWD",
            "nationality": None,
            "confidence": 0.5,
        }
    ]
    external = [
        ResolvedPlayer(
            name="Player B",
            team="FC2",
            position="MID",
            nationality="Test",
            source="sportsdb",
            confidence=0.8,
        ),
    ]

    merged = resolver._merge(local, external)
    assert len(merged) == 2
    assert merged[0].name == "Player B"
    assert merged[0].confidence == 0.8


@pytest.mark.asyncio
async def test_player_resolver_merge_dedup():
    from src.resolver import PlayerResolver, ResolvedPlayer

    resolver = PlayerResolver()
    external = [
        ResolvedPlayer(
            name="Cristiano Ronaldo",
            team="Al-Nassr",
            position="FW",
            nationality="Portugal",
            source="sportsdb",
            confidence=0.9,
        ),
    ]

    merged = resolver._merge([], external)
    assert len(merged) == 1
    assert merged[0].name == "Cristiano Ronaldo"
    assert merged[0].source == "sportsdb"


def test_format_player_label():
    from src.resolver import ResolvedPlayer, format_player_label

    p = ResolvedPlayer(
        name="Test",
        team="FC",
        position="FWD",
        nationality="T",
        source="local",
        confidence=0.9,
    )
    label = format_player_label(p)
    assert "Test" in label
    assert "FC" in label
    assert "FWD" in label


# ── Phase 10: PesdbClient Tests ─────────────────────────────────────

SAMPLE_PESDB_HTML = """\
<html>
<body>
<table class="players">
<tr>
  <th>Position</th><th>Player Name</th><th>Team Name</th><th>Nationality</th><th>Height</th><th>Weight</th><th>Age</th><th>Overall Rating</th>
</tr>
<tr>
  <td class="posCF"><div title="Goal Poacher">CF</div></td>
  <td class="left"><a href="./?id=123">Kylian Mbappé</a></td>
  <td class="left"><a href="./?all=1&amp;club_team=Madrid+Chamartin+B">Madrid Chamartin B</a></td>
  <td class="left"><a href="./?all=1&amp;nationality=France">France</a></td>
  <td>178</td>
  <td>75</td>
  <td>27</td>
  <td class="selected c0">97</td>
</tr>
<tr>
  <td class="posRWF"><div title="Prolific Winger">RWF</div></td>
  <td class="left"><a href="./?id=456">Kylian Mbappé</a></td>
  <td class="left"><a href="./?all=1&amp;club_team=Paris+Saint-Germain">Paris Saint-Germain</a></td>
  <td class="left"><a href="./?all=1&amp;nationality=France">France</a></td>
  <td>178</td>
  <td>75</td>
  <td>27</td>
  <td class="selected c0">91</td>
</tr>
</table>
</body>
</html>"""


@pytest.mark.asyncio
async def test_pesdb_client_search_parses_table():
    from src.data_sync.pesdb_client import PesdbClient

    client = PesdbClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = SAMPLE_PESDB_HTML
    client._client.get.return_value = mock_response

    cards = await client.search_player("Kylian Mbappé")
    assert len(cards) == 2
    assert cards[0].name == "Kylian Mbappé"
    assert cards[0].ovr == 97
    assert cards[0].position == "CF"
    assert cards[0].team == "Madrid Chamartin B"
    assert cards[0].nationality == "France"
    assert cards[0].age == 27
    assert cards[0].height == "178"
    assert cards[0].weight == "75"
    assert cards[1].ovr == 91
    assert cards[1].team == "Paris Saint-Germain"
    await client.close()


@pytest.mark.asyncio
async def test_pesdb_client_get_player_data_returns_best():
    from src.data_sync.pesdb_client import PesdbClient

    client = PesdbClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = SAMPLE_PESDB_HTML
    client._client.get.return_value = mock_response

    data = await client.get_player_data("Kylian Mbappé")
    assert data is not None
    assert data.name == "Kylian Mbappé"
    assert data.highest_ovr == 97
    assert data.base_ovr == 91
    assert data.cards_count == 2
    assert data.position == "CF"
    assert data.team == "Madrid Chamartin B"
    assert data.age == 27
    assert data.height == "178"
    assert data.weight == "75"
    await client.close()


@pytest.mark.asyncio
async def test_pesdb_client_empty_html():
    from src.data_sync.pesdb_client import PesdbClient

    client = PesdbClient()
    client._client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = "<html><body>No data</body></html>"
    client._client.get.return_value = mock_response

    cards = await client.search_player("Nonexistent")
    assert len(cards) == 0

    data = await client.get_player_data("Nonexistent")
    assert data is None
    await client.close()


@pytest.mark.asyncio
async def test_pesdb_client_network_error():
    from src.core.exceptions import ApiConnectionError
    from src.data_sync.pesdb_client import PesdbClient

    client = PesdbClient()
    client._client = AsyncMock()
    client._client.get.side_effect = ApiConnectionError("Network down")

    with pytest.raises(ApiConnectionError):
        await client.search_player("Mbappé")
    await client.close()


@pytest.mark.asyncio
async def test_pesdb_client_close():
    from src.data_sync.pesdb_client import PesdbClient

    client = PesdbClient()
    client._client = AsyncMock()
    await client.close()
    assert client._client is None


# ── Phase 10: Calculator baseline_rating & weight normalization ──────


def test_calculator_weight_normalization():
    calc = CalculatorEngine()

    scores = calc.calculate_from_data(None, [], 0.0)
    assert scores is not None
    assert scores["potential_score"] > 0


def test_calculator_baseline_rating_override():
    from src.engine.calculator import CalculatorEngine

    calc = CalculatorEngine()
    scores = calc.calculate_from_data(
        None,
        [],
        0.0,
        team_name="real-madrid",
        league_name="la-liga",
        baseline_rating=97.0,
    )
    assert scores is not None
    assert scores["reputation_score"] == 0.97


def test_calculator_baseline_rating_clamped():
    from src.engine.calculator import CalculatorEngine

    calc = CalculatorEngine()
    scores_over = calc.calculate_from_data(None, [], 0.0, baseline_rating=150.0)
    assert scores_over is not None
    assert scores_over["reputation_score"] == 1.0

    scores_under = calc.calculate_from_data(None, [], 0.0, baseline_rating=-10.0)
    assert scores_under is not None
    assert scores_under["reputation_score"] == 0.0


def test_calculator_fallback_reputation():
    from src.engine.calculator import CalculatorEngine

    calc = CalculatorEngine()
    scores = calc.calculate_from_data(
        None,
        [],
        0.0,
        team_name="real-madrid",
        league_name="la-liga",
        age=25,
    )
    assert scores is not None
    assert scores["reputation_score"] > 0.5
    assert "reputation_score" in scores


# ── Phase 10: Output print_detailed_result ──────────────────────────


def test_print_detailed_result_basic(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.output import print_detailed_result

    print_detailed_result(
        name="Test Player",
        scores={
            "form_score": 0.85,
            "performance_score": 0.91,
            "consistency_score": 0.90,
            "sentiment_score": 0.50,
        },
        efootball_data={
            "ovr": 97,
            "position": "CF",
            "team": "Madrid",
            "age": 27,
            "height": "178cm",
            "weight": "75kg",
        },
        prediction={"action": "KEEP", "reason": "Solid", "score": 87.3, "probability": 0.702},
    )
    captured = capsys.readouterr()
    assert "Test Player" in captured.out
    assert "REAL-WORLD DATA" in captured.out
    assert "eFOOTBALL DATA" in captured.out
    assert "PREDICTION" in captured.out
    assert "97" in captured.out
    assert "KEEP" in captured.out


def test_print_detailed_result_json_mode(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.output import print_detailed_result, set_json_mode

    set_json_mode(True)
    print_detailed_result(
        name="JSON Player",
        scores={"form_score": 0.8},
        efootball_data={"ovr": 95},
        prediction={"action": "FUSE", "reason": "Low"},
    )
    captured = capsys.readouterr()
    assert "JSON Player" in captured.out
    assert "form_score" in captured.out
    assert "ovr" in captured.out
    assert "FUSE" in captured.out
    set_json_mode(False)


def test_print_detailed_result_minimal(capsys: pytest.CaptureFixture[str]) -> None:
    from src.ui.output import print_detailed_result

    print_detailed_result(name="Minimal")
    captured = capsys.readouterr()
    assert "Minimal" in captured.out
