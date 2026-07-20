[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python)](https://python.org)
[![Ruff](https://img.shields.io/badge/code%20style-ruff-000000?style=flat-square)](https://docs.astral.sh/ruff)
[![Basedpyright](https://img.shields.io/badge/type%20checked-basedpyright-2e7d32?style=flat-square)](https://basedpyright.readthedocs.io)

# PitchPredictor

**FUT / eFootball player prediction** — Predict which players are worth keeping for upgrades and which should be fused away.

Combines **real-world match data** (SportScore), **eFootball OVR ratings** (pesdb.net), and a **weighted prediction engine** to produce clear KEEP / EVALUATE / FUSE recommendations via an interactive CLI.

---

## Features

- **Gradio Web UI** — Two-tab interface: Scout & Analyze (search + analyze + save) and My Collection (roster + sync + details).
- **Player Search & Auto-Discovery** — Fuzzy name matching across local DB, TheSportsDB, and Wikipedia.
- **Real-World Match Data** — Form, performance, consistency, and sentiment sourced from SportScore.
- **eFootball OVR Ratings** — Actual game ratings from pesdb.net as a baseline instead of guesswork.
- **Hybrid Prediction Engine** — 5 weighted factors (form, performance, sentiment, consistency, reputation) auto-normalized to sum 1.0.
- **Trend-Aware Recommendations** — Compares current score vs recent history to detect uptrends/downtrends.
- **Guest Analysis** — Scout a player instantly without adding them to your collection.
- **Rich CLI** — Color-coded output with structured sections (Real-World → eFootball → Prediction).

---

## Quick Start (Gradio UI)

```bash
git clone https://github.com/<your-org>/PitchPredictor.git
cd PitchPredictor
pip install -r requirements.txt
python src/main.py --gradio
```

Opens a two-tab web UI:
- **Scout & Analyze** — search a player, select from results, click Analyze, then Save to Collection.
- **My Collection** — view roster, sync player data, view predictions & recommendations.

## Quick Start (CLI)

```bash
git clone https://github.com/<your-org>/PitchPredictor.git
cd PitchPredictor
pip install -r requirements.txt
python -m src.ui.cli init
```

Copy `.env.example` to `.env` and adjust weights if desired:

```bash
cp .env.example .env
```

---

## Usage

### Scout a player on the fly

```bash
python -m src.ui.cli guest-analyze "Kylian Mbappé"
```

### Add a player to your collection

```bash
python -m src.ui.cli player-add "Erling Haaland"
```

### Sync latest data & predict

```bash
python -m src.ui.cli sync
python -m src.ui.cli predict 1
```

### View your roster

```bash
python -m src.ui.cli roster
```

### Search across multiple sources

```bash
python -m src.ui.cli search "Ronaldo"
```

See [USAGE.md](USAGE.md) for the full command reference.

---

## How It Works

### Data Pipeline

```
guest-analyze "Kylian Mbappé"
  ├─ SportScoreClient → form, performance, match logs
  ├─ PesdbClient      → eFootball OVR rating (97/100)
  └─ CalculatorEngine → weighted hybrid score → recommendation
```

### Scoring Weights

| Factor        | Default Weight | Source             |
|---------------|----------------|--------------------|
| Recent Form   | 0.40           | SportScore matches |
| Performance   | 0.30           | Season stats       |
| Sentiment     | 0.15           | News headlines     |
| Consistency   | 0.15           | Start frequency    |
| Reputation    | 0.20           | eFootball OVR      |

Weights are **auto-normalized** so they always sum to 1.0 regardless of configuration.

See [SCORING.md](SCORING.md) for the complete scoring formula, sub-score calculations, trend detection, and recommendation thresholds.

### Output

```
[ Kylian Mbappé ]

  REAL-WORLD DATA (SportScore)
    Form:           0.850
    Performance:    0.910
    Consistency:    0.900
    Sentiment:      0.500

  eFOOTBALL DATA (pesdb.net)
    Overall Rating: 97/100
    Position:       CF (Goal Poacher)
    Team:           Madrid Chamartin B
    Age:            27  |  178cm  |  75kg

  PREDICTION (Hybrid)
    Potential Score:      84.9/100
    Upgrade Probability:  70.2%
    Recommendation:       KEEP
    Reason:               Solid upgrade potential (uptrend)
```

### Recommendation Actions

| Action     | Meaning                                          |
|------------|--------------------------------------------------|
| **KEEP**   | Strong upgrade potential — save for future use    |
| **EVALUATE** | Uncertain — wait for more match data          |
| **FUSE**   | Low potential — safe to use as fusion material    |

---

## Configuration

All settings are in `.env`:

```ini
SPORTSCORE_SRC=pitchpredictor-cli
WEIGHT_RECENT_FORM=0.40
WEIGHT_PERFORMANCE=0.30
WEIGHT_SENTIMENT=0.15
WEIGHT_CONSISTENCY=0.15
WEIGHT_REPUTATION=0.20
DATABASE_PATH=data/database.sqlite
```

---

## Tech Stack

- **Python 3.10+** with strict type hints
- **Gradio** — Web UI framework (Lit-based Shadow DOM components)
- **Rich** — Terminal UI formatting
- **Typer** — CLI framework
- **HTTPS / httpx** — Async HTTP client
- **SQLite** — Local database
- **Ruff** — Linting & formatting
- **Basedpyright** — Static type checking
- **Pytest** — Testing framework

---

## Development

```bash
# Install dev dependencies
pip install -r requirements.txt

# Format & lint
poetry run ruff format .
poetry run ruff check .

# Type check
poetry run basedpyright

# Run tests
poetry run pytest
```

---

## Project Structure

```
src/
├── main.py                    # Entry point (--gradio flag)
├── config.py                  # Environment config
├── core/
│   ├── orchestrator.py        # Business logic orchestration
│   ├── types.py               # Domain-specific types
│   └── exceptions.py          # Custom exceptions
├── engine/
│   ├── calculator.py          # Scoring engine
│   └── features.py            # Feature extraction
├── data_sync/
│   ├── sportscore_client.py   # Real-world match data
│   ├── pesdb_client.py        # eFootball OVR ratings
│   ├── wikipedia_client.py    # Name disambiguation
│   ├── sportsdb_client.py     # Team/player metadata
│   ├── news_scraper.py        # Sentiment analysis
│   └── api_client.py          # Base HTTP client
├── recommendation/
│   └── engine.py              # KEEP/EVALUATE/FUSE logic
├── database/
│   ├── models.py              # SQLite schema
│   ├── repository.py          # Data access layer
│   └── connection.py          # DB connection pool
├── ui/
│   ├── cli.py                 # CLI commands
│   ├── gradio_app.py          # Gradio web UI (2 tabs)
│   ├── app.py                 # Application state
│   ├── output.py              # Output formatting
│   ├── presenter.py           # Presentation layer
│   ├── selector.py            # Interactive selection
│   └── commands/              # Per-command modules
└── guest/
    └── analyzer.py            # Guest analysis workflow
tests/
└── ...                        # Mirror of src/
```

---

## License

MIT
