# PitchPredictor — Scoring & Prediction Engine

## Data Sources

| Source | What it provides |
|---|---|
| **SportScore API** | Season stats (goals, assists, minutes, rating), recent match appearances (started/benched, goals), player metadata (team, league, nationality) |
| **pesdb.net** | eFootball in-game OVR rating (e.g., 97/100) — used as reputation anchor |
| **Google News RSS** | News headline sentiment via TextBlob polarity (-1 to +1) |
| **SQLite DB** | Cached data + historical predictions (for trend detection) |

---

## Score Formula

Five sub-scores are computed and combined with normalized weights:

| Sub-score | How it's computed | Code default |
|---|---|---|
| **Form** | Weighted avg of recent matches with exponential decay (recent matches weighted more), capped at 1.0 | 0.25 |
| **Performance** | `0.4 × goals_per_game + 0.25 × assists_per_game + 0.35 × minutes_per_game`, capped at 1.0 | 0.20 |
| **Sentiment** | `(polarity + 1) / 2` — maps TextBlob polarity [-1, +1] to [0, 1] | 0.05 |
| **Consistency** | `1 - std(started_flag)` over recent matches — perfect consistency = 1.0 | 0.10 |
| **Reputation** | `OVR / 100` if eFootball data exists; otherwise computed from team prestige, league strength, and age (Gaussian curve peaking at age 25) | 0.40 |

Weights are auto-normalized so they always sum to 1.0:

```
raw = Σ(normalized_weight × sub_score)
potential_score = clamp(raw × 100, 0, 100)
upgrade_probability = sigmoid(raw - 0.5) × 0.8 + 0.1
```

---

## Trend Detection (z-score Adjustment)

Only applies to players already tracked in the database (has prediction history). Compares the current score against the last 5 stored predictions:

```
z_score = (current_score - mean) / max(std, 3.0)
effective_score = clamp(current_score + z_score × 2, 0, 100)
```

- A rising player gets a positive z-score boost → easier to reach KEEP
- A declining player gets a negative penalty → easier to reach FUSE
- External/guest analysis has no history → z-score is skipped, effective_score = raw score

---

## Recommendation Thresholds

The final action depends on `effective_score` (potentially trend-adjusted) and `upgrade_probability`:

| Condition | Action | Meaning |
|---|---|---|
| `score ≥ 60` AND `prob > 0.4` | **KEEP** | Solid upgrade potential, worth keeping |
| `score ≥ 45` AND `prob > 0.3` | **KEEP** | Lower threshold, same action |
| `score ≥ 35` | **EVALUATE** | Uncertain — wait for more match data |
| `score ≥ 25` | **WATCH** | Low data — scout before using |
| else | **FUSE** | Low potential — safe to use as fusion material |

---

## Configuration

All weights can be overridden in `.env`. Values below are the `.env.example` defaults (code defaults differ — see the table above):

```ini
WEIGHT_RECENT_FORM=0.40
WEIGHT_PERFORMANCE=0.30
WEIGHT_SENTIMENT=0.15
WEIGHT_CONSISTENCY=0.15
WEIGHT_REPUTATION=0.20
```
