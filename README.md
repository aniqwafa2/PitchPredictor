[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python)](https://python.org)
[![Ruff](https://img.shields.io/badge/code%20style-ruff-000000?style=flat-square)](https://docs.astral.sh/ruff)
[![Basedpyright](https://img.shields.io/badge/type%20checked-basedpyright-2e7d32?style=flat-square)](https://basedpyright.readthedocs.io)

# PitchPredictor

**FUT / eFootball player prediction** — predicts which players are worth keeping for upgrades and which should be fused away. Combines real-world match data (SportScore), eFootball OVR ratings (pesdb.net), and a weighted prediction engine to produce KEEP / EVALUATE / WATCH / FUSE recommendations.

## Features

- **Gradio Web UI** — Two-tab interface: Scout & Analyze (search + analyze + save) and My Collection (roster + sync + details)
- **Real-World Match Data** — Form, performance, consistency, and sentiment sourced from SportScore
- **eFootball OVR Ratings** — Actual game ratings from pesdb.net as a baseline
- **Hybrid Prediction Engine** — 5 weighted factors auto-normalized to sum 1.0
- **Trend-Aware Recommendations** — Compares current score vs recent history to detect uptrends/downtrends
- **Rich CLI** — Color-coded output with structured sections

## Quick Start

```bash
git clone https://github.com/<your-org>/PitchPredictor.git
cd PitchPredictor
pip install -r requirements.txt
cp .env.example .env
```

Then choose your interface:

**Web UI**
```bash
python src/main.py --gradio
```

**CLI**
```bash
python -m src.ui.cli init
python -m src.ui.cli guest-analyze "Kylian Mbappé"
```

## Documentation

- **[USAGE.md](USAGE.md)** — Full Gradio UI walkthrough, CLI command reference, and data storage schema
- **[SCORING.md](SCORING.md)** — Scoring formula, sub-score calculations, trend detection, recommendation thresholds, and configuration

## Tech Stack

Python 3.10+ · Gradio · Rich · Typer · httpx · SQLite · Ruff · Basedpyright · Pytest

## Development

```bash
pip install -r requirements.txt
poetry run ruff format .
poetry run ruff check .
poetry run basedpyright
poetry run pytest
```

## License

MIT
