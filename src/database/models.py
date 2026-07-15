import sqlite3

from src.database.connection import get_connection

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS players (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    slug            TEXT UNIQUE,
    position        TEXT,
    team            TEXT,
    league          TEXT,
    nationality     TEXT,
    national_team   TEXT,
    efootball_ovr   INTEGER,
    efootball_base_ovr INTEGER,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS player_season_stats (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id       INTEGER NOT NULL REFERENCES players(id),
    competition     TEXT,
    team            TEXT,
    matches         INTEGER DEFAULT 0,
    goals           INTEGER DEFAULT 0,
    assists         INTEGER DEFAULT 0,
    minutes         INTEGER DEFAULT 0,
    rating          INTEGER DEFAULT 0,
    shots           INTEGER DEFAULT 0,
    shots_on_target INTEGER DEFAULT 0,
    passes          INTEGER DEFAULT 0,
    passes_accuracy INTEGER DEFAULT 0,
    tackles         INTEGER DEFAULT 0,
    interceptions   INTEGER DEFAULT 0,
    dribbles        INTEGER DEFAULT 0,
    key_passes      INTEGER DEFAULT 0,
    yellow_cards    INTEGER DEFAULT 0,
    red_cards       INTEGER DEFAULT 0,
    fetched_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS match_appearances (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id       INTEGER NOT NULL REFERENCES players(id),
    match_date      DATE NOT NULL,
    competition     TEXT,
    opponent        TEXT,
    is_home         INTEGER DEFAULT 0,
    home_score      INTEGER,
    away_score      INTEGER,
    minutes_played  INTEGER DEFAULT 0,
    goals           INTEGER DEFAULT 0,
    assists         INTEGER DEFAULT 0,
    started         INTEGER DEFAULT 0,
    match_slug      TEXT,
    fetched_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS my_players (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id       INTEGER NOT NULL UNIQUE REFERENCES players(id),
    added_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS predictions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id           INTEGER NOT NULL REFERENCES players(id),
    potential_score     REAL,
    upgrade_probability REAL,
    recommendation      TEXT,
    form_score          REAL,
    performance_score   REAL,
    sentiment_score     REAL,
    consistency_score   REAL,
    calculated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sentiment (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id       INTEGER NOT NULL REFERENCES players(id),
    source          TEXT,
    headline        TEXT,
    polarity        REAL,
    fetched_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_player_stats_player ON player_season_stats(player_id);
CREATE INDEX IF NOT EXISTS idx_match_app_player ON match_appearances(player_id);
CREATE INDEX IF NOT EXISTS idx_predictions_player ON predictions(player_id);
CREATE INDEX IF NOT EXISTS idx_sentiment_player ON sentiment(player_id);
CREATE INDEX IF NOT EXISTS idx_players_name ON players(name);
"""


MIGRATIONS = [
    "ALTER TABLE players ADD COLUMN nationality TEXT",
    "ALTER TABLE players ADD COLUMN national_team TEXT",
    "ALTER TABLE predictions ADD COLUMN reputation_score REAL DEFAULT 0.0",
    "ALTER TABLE players ADD COLUMN efootball_ovr INTEGER",
    "ALTER TABLE players ADD COLUMN efootball_base_ovr INTEGER",
]


def init_db() -> None:
    conn = get_connection()
    conn.executescript(SCHEMA_SQL)
    for stmt in MIGRATIONS:
        try:
            conn.execute(stmt)
        except sqlite3.OperationalError:
            pass
    conn.commit()
