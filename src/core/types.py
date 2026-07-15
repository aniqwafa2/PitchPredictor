from typing import TypedDict


class EfootballRow(TypedDict, total=False):
    ovr: int
    base_ovr: int
    cards_count: int
    position: str
    team: str
    age: int | None
    height: str
    weight: str
    name: str


class PlayerRow(TypedDict, total=False):
    id: int
    name: str
    slug: str | None
    position: str | None
    team: str | None
    league: str | None
    nationality: str | None
    national_team: str | None
    efootball_ovr: int | None
    efootball_base_ovr: int | None
    confidence: float


class SeasonStatsRow(TypedDict, total=False):
    id: int
    player_id: int
    competition: str
    team: str
    matches: int
    goals: int
    assists: int
    minutes: int
    rating: int
    shots: int
    shots_on_target: int
    passes: int
    passes_accuracy: int
    tackles: int
    interceptions: int
    dribbles: int
    key_passes: int


class MatchAppearanceRow(TypedDict, total=False):
    id: int
    player_id: int
    match_date: str
    competition: str
    opponent: str
    is_home: bool | int
    home_score: int | None
    away_score: int | None
    minutes_played: int
    goals: int
    assists: int
    started: bool | int
    match_slug: str


class MyPlayerRow(TypedDict, total=False):
    id: int
    player_id: int
    name: str
    slug: str | None
    team: str | None
    position: str | None


class MyPlayerWithPredictionRow(MyPlayerRow, total=False):
    potential_score: float | None
    upgrade_probability: float | None
    recommendation: str | None
    calculated_at: str | None


class PredictionRow(TypedDict, total=False):
    id: int
    player_id: int
    potential_score: float
    upgrade_probability: float
    recommendation: str
    form_score: float
    performance_score: float
    sentiment_score: float
    consistency_score: float
    reputation_score: float
    calculated_at: str


class ScoresResult(TypedDict):
    potential_score: float
    upgrade_probability: float
    form_score: float
    performance_score: float
    sentiment_score: float
    consistency_score: float
    reputation_score: float


class RecommendationResult(TypedDict):
    action: str
    reason: str
    score: float
    probability: float
    z_score: float


class SyncResult(TypedDict):
    name: str
    rec: str


class AnalysisResult(TypedDict, total=False):
    player_info: dict[str, object]
    scores: ScoresResult
    recommendation: RecommendationResult
    source: str
    player_id: int | None
    season_stats: object
    match_appearances: list[dict[str, object]]
    error: str
