# PitchPredictor — User Guide

Gacha collection assistant for FUT / eFootball — predicts which players are worth keeping for upgrades and which should be fused away.

---

## Gradio Web UI

Launch the two-tab web interface:

```bash
python src/main.py --gradio
```

### Scout & Analyze Tab

```
[Player Name                    ]   ← full-width text input
[Search]                           ← button below input
Search status message              ← feedback area
[Select a player ▼]                ← dropdown, appears after search
[Analyze]                          ← visible after player selected
Analysis complete / error message  ← status below analyze button
┌───────────────┬──────────────────┐
│ Player Info    │ Recommendation   │
├───────────────┼──────────────────┤
│ Scores         │ Trend            │
└───────────────┴──────────────────┘
[Save to Collection]               ← at the bottom, visible after analysis
```

Flow: enter name → click Search → select from dropdown → click Analyze → review results → Save to Collection.

### My Collection Tab

Shows your tracked players roster with sync controls. Select a row to view player details, predictions, and trends.

---

## CLI Commands

### `init`

Create the database and tables:

```bash
python -m src.ui.app init
```

### `player-add <name>`

Search and add a player by name. The tool auto-detects position, club, and national team.

```bash
python -m src.ui.app player-add "Erling Haaland"
```

If multiple matches are found, an interactive picker is shown:

```
Multiple players found. Please select:
  [0] Fernando Torres (Spain, FWD)
  [1] Fernando Torres (CD Universidad Católica, MID)
Enter number: 0
```

Skip the search prompt by passing a slug directly:

```bash
python -m src.ui.app player-add "Erling Haaland" --slug erling-haaland
```

### `player-list`

List all tracked players with ID, name, slug, team, and position:

```bash
python -m src.ui.app player-list
```

### `player-remove <id>`

Remove a player and all associated data by ID:

```bash
python -m src.ui.app player-remove 3
```

Skip the confirmation prompt with `--force` / `-f`.

### `sync`

Fetch the latest match data, season stats, and sentiment for all tracked players:

```bash
python -m src.ui.app sync
```

Sync a specific player:

```bash
python -m src.ui.app sync --player-id 1
```

### `track <id>`

Mark a player as part of your in-game collection (appears on the roster):

```bash
python -m src.ui.app track 1
```

### `roster`

Show your tracked players with current prediction scores and KEEP / FUSE recommendations:

```bash
python -m src.ui.app roster
```

### `predict <id>`

Get a detailed prediction for a single player:

```bash
python -m src.ui.app predict 1
```

### `predict-all`

Run predictions for all tracked players:

```bash
python -m src.ui.app predict-all
```

### `guest-analyze <name>`

Scout any player by name and get an instant recommendation **without saving them to your collection**. If the player is already in the local database, analysis runs immediately. Otherwise, it offers to fetch live data.

```bash
python -m src.ui.app guest-analyze "Kylian Mbappé"
```

Output example:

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

The result is ephemeral — nothing is saved unless you confirm at the final "Save to collection?" prompt.

### `search <name>`

Search for a player by partial name across three sources — local database, TheSportsDB, and Wikipedia — then pick an action from the interactive menu.

```bash
python -m src.ui.app search "Ronaldo"
```

Example flow:

```
  -> Cristiano Ronaldo (Al-Nassr, Centre-Forward) — confidence: 58%

What would you like to do?
  [0] Add player to collection
  [1] Analyze as guest
  [2] Track in roster
  [3] Sync data & predict
  [4] Get prediction
  [q] Cancel
```

---

## How Predictions Work

### Scoring Factors

| Factor       | Source               | Default Weight |
|--------------|----------------------|----------------|
| Recent Form  | Scored match history | 0.40           |
| Performance  | Season stats         | 0.30           |
| Sentiment    | News headline tone   | 0.15           |
| Consistency  | Start frequency      | 0.15           |
| Reputation   | eFootball OVR rating | 0.20           |

All weights are auto-normalized to sum to 1.0.

### Trend Detection

The engine compares the current score against the player's 5 most recent predictions:

| Trend         | Effect                  |
|---------------|-------------------------|
| Strong uptrend | Score boosted (easier to reach KEEP) |
| Mild uptrend  | Slight boost            |
| Stable        | Standard thresholds     |
| Downtrend     | Score penalized (easier to reach FUSE) |

### Recommendation Actions

| Action     | Meaning                                    |
|------------|--------------------------------------------|
| **KEEP**   | Strong upgrade potential — save for later  |
| **EVALUATE** | Uncertain — wait for more match data     |
| **FUSE**   | Low potential — safe to use as material    |

---

## Configuration

Copy `.env.example` to `.env` and adjust:

```ini
SPORTSCORE_SRC=pitchpredictor-cli
DATABASE_PATH=data/database.sqlite
WEIGHT_RECENT_FORM=0.40
WEIGHT_PERFORMANCE=0.30
WEIGHT_SENTIMENT=0.15
WEIGHT_CONSISTENCY=0.15
WEIGHT_REPUTATION=0.20
```

---

## Data Storage

All data lives in `data/database.sqlite`. Tables:

- `players` — tracked players with club and national team info
- `player_season_stats` — season statistics from SportScore
- `match_appearances` — individual match data (club + international)
- `my_players` — players in your personal collection
- `predictions` — historical prediction scores (used for trend detection)
- `sentiment` — cached news headline sentiment
- `efootball_data` — cached eFootball OVR ratings from pesdb.net
