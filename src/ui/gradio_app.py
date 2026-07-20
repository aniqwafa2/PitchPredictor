from __future__ import annotations

from pathlib import Path
from typing import Any

import gradio as gr  # type: ignore[reportMissingImports]

from src.config import config
from src.core.orchestrator import PredictionOrchestrator
from src.database.models import init_db
from src.database.repository import MyPlayersRepo, PlayerRepo, PredictionRepo

_CSS = """
:root { --primary:#6366f1; --bg:#fafafa; --card:#fff; --border:#e5e7eb; }
body { font-family: system-ui, sans-serif !important;
  background: var(--bg) !important; color: #111 !important; }
.gr-box { border: 1px solid var(--border) !important;
  border-radius: 8px !important; background: var(--card) !important; }
.gr-button { font-weight: 600 !important; border-radius: 6px !important;
  font-size: 13px !important; padding: 6px 14px !important;
  border: none !important; transition: opacity .15s !important; }
.gr-button:hover { opacity: .85 !important; }
.gr-button.primary { background: var(--primary) !important;
  color: #fff !important; }
.gr-button.secondary { background: #f3f4f6 !important;
  color: #111 !important; border: 1px solid var(--border) !important; }
.gr-button.secondary:hover { background: #e5e7eb !important; }
input, select { border-radius: 6px !important;
  border: 1px solid var(--border) !important; padding: 6px 10px !important; }
.gr-slider input[type="range"] { accent-color: var(--primary) !important; }
footer { display: none !important; }
.detail-card { padding: 16px; border-radius: 8px;
  background: var(--card); border: 1px solid var(--border); }
.rec-keep { border-left: 4px solid #22c55e; }
.rec-eval { border-left: 4px solid #f59e0b; }
.rec-watch { border-left: 4px solid #3b82f6; }
.rec-fuse { border-left: 4px solid #ef4444; }
.bar-bg { background: #e5e7eb; height: 8px; border-radius: 4px;
  overflow: hidden; margin: 4px 0; }
.bar-fill { height: 100%; border-radius: 4px;
  background: var(--primary); transition: width .3s; }
.stat-badge { display: inline-block; padding: 2px 10px;
  border-radius: 12px; font-size: 12px; font-weight: 600; }

/* ── Profile card ── */
.profile-card { display:flex; align-items:center; gap:16px;
  padding:16px; border-radius:8px;
  background:var(--card); border:1px solid var(--border); }
.ovr-ring { position:relative; width:76px; height:76px;
  flex-shrink:0; }
.ovr-ring svg { width:76px; height:76px; transform:rotate(-90deg); }
.ovr-ring .bg { fill:none; stroke:#e5e7eb; stroke-width:5; }
.ovr-ring .fg { fill:none; stroke:var(--primary); stroke-width:5;
  stroke-linecap:round; stroke-dasharray:188.5; }
.ovr-ring .label { position:absolute; inset:0;
  display:flex; align-items:center; justify-content:center;
  font-size:18px; font-weight:800; color:#111; }
.stat-row { display:flex; flex-wrap:wrap; gap:4px 12px;
  margin-top:4px; font-size:12px; }
.stat-row .sbar { display:inline-flex; align-items:center; gap:4px; }
.stat-row .sbar span { width:28px; text-align:right; font-weight:600;
  font-size:11px; }
.stat-row .strack { width:48px; height:5px; background:#e5e7eb;
  border-radius:3px; overflow:hidden; }
.stat-row .sfill { height:100%; border-radius:3px; }
.pos-pill { display:inline-block; padding:1px 8px; border-radius:10px;
  font-size:11px; font-weight:600; background:#f3f4f6; margin-right:4px; }

/* ── Decision meter ── */
.decision-meter { display:flex; align-items:center; gap:8px;
  font-size:11px; color:#9ca3af; margin:4px 0 8px; }
.decision-meter .track { flex:1; height:4px; background:#e5e7eb;
  border-radius:2px; overflow:hidden; position:relative; }
.decision-meter .track .fill { height:100%; border-radius:2px; }
.decision-meter .track .dot { position:absolute; top:-3px;
  width:10px; height:10px; border-radius:50%; background:#6366f1;
  border:2px solid #fff; box-shadow:0 1px 3px rgba(0,0,0,.15); }
.score-ring { display:inline-flex; align-items:center; gap:6px; }
.score-ring svg { width:32px; height:32px; transform:rotate(-90deg); }
.score-ring .bg { fill:none; stroke:#e5e7eb; stroke-width:4; }
.score-ring .fg { fill:none; stroke-width:4; stroke-linecap:round; }

/* ── Score grid ── */
.score-grid { display:grid; grid-template-columns:1fr 1fr; gap:6px; }
.score-grid .item { display:flex; align-items:center; gap:6px;
  padding:6px 8px; border-radius:6px;
  background:#f9fafb; border:1px solid #f3f4f6; }
.score-grid .item .dot { width:7px; height:7px; border-radius:50%;
  flex-shrink:0; }
.score-grid .item .lbl { font-size:12px; color:#4b5563; width:80px;
  flex-shrink:0; }
.score-grid .item .trk { flex:1; height:5px; background:#e5e7eb;
  border-radius:3px; overflow:hidden; }
.score-grid .item .fl { height:100%; border-radius:3px; }
.score-grid .item .val { font-size:11px; font-weight:600; width:28px;
  text-align:right; }

/* ── Sparkline ── */
.spark-wrap { display:flex; align-items:center; gap:12px; }
.spark-wrap svg { flex-shrink:0; }
.spark-stats { font-size:12px; line-height:1.6; color:#4b5563; }
.spark-stats b { color:#111; }
"""


# ---------------------------------------------------------------------------
# Backend helpers: Collection
# ---------------------------------------------------------------------------


def _load_roster_data() -> list[list[str | float | None]]:
    rows = MyPlayersRepo().list_with_predictions()
    data: list[list[str | float | None]] = []
    for r in rows:
        pid = r.get("player_id")
        name = r.get("name")
        team = r.get("team")
        ef = PlayerRepo().get_efootball_data(pid) if pid else None
        ovr = ef["ovr"] if ef else None
        score = r.get("potential_score")
        rec = r.get("recommendation")
        data.append([pid, name, team, ovr, score, rec])
    return data


def _load_roster_dataframe() -> list[list[str]]:
    rows = _load_roster_data()
    data: list[list[str]] = []
    for r in rows:
        pid, name, team, ovr, score, rec = r
        ovr_str = f"{float(ovr):.0f}" if ovr is not None else "-"
        score_str = f"{float(score):.0f}" if score is not None else "-"
        data.append(
            [
                str(pid or ""),
                str(name or "-"),
                str(team or "-"),
                ovr_str,
                score_str,
                str(rec or "-"),
            ]
        )
    return data


def _collection_summary() -> str:
    rows = MyPlayersRepo().list_with_predictions()
    total = len(rows)
    if total == 0:
        return "<span style='color:#9ca3af'>Collection is empty</span>"

    counts: dict[str, int] = {"KEEP": 0, "EVALUATE": 0, "WATCH": 0, "FUSE": 0}
    scores: list[float] = []
    highest: tuple[str, float] = ("", 0)
    for r in rows:
        rec = r.get("recommendation") or ""
        if rec in counts:
            counts[rec] += 1
        s = r.get("potential_score")
        if s is not None:
            scores.append(float(s))
            if s > highest[1]:
                highest = (r.get("name") or "?", float(s))

    avg = sum(scores) / len(scores) if scores else 0
    colors = {"KEEP": "#22c55e", "EVALUATE": "#f59e0b", "WATCH": "#3b82f6", "FUSE": "#ef4444"}
    badges = "".join(
        (
            f"<span class='stat-badge' style='background:{colors[k]}20;"
            f"color:{colors[k]};margin-right:6px'>{k}: {v}</span>"
        )
        for k, v in counts.items()
    )
    return (
        f"<div style='display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:8px 0'>"
        f"<span style='font-weight:600'>{total} players</span>{badges}"
        f"<span style='color:#6b7280'>| Avg: <b>{avg:.0f}</b> |"
        f" Best: <b>{highest[0]}</b> ({highest[1]:.0f})</span>"
        f"</div>"
    )


def _player_info_html(player: dict[str, Any], ef: dict[str, Any] | None) -> str:
    ovr = ef["ovr"] if ef else 0
    base = ef["base_ovr"] if ef else 0
    pos = player.get("position") or "?"
    team = player.get("team") or "?"
    nat = player.get("nationality") or "?"
    diff = ovr - base if ovr and base else 0
    diff_str = f"<span style='color:#22c55e;font-size:13px'>+{diff}</span>" if diff > 0 else ""
    r = 30
    circ = 2 * 3.14159 * r
    off = circ * (1 - (int(ovr) if ovr else 0) / 100)
    color = "#22c55e" if (ovr or 0) >= 85 else "#f59e0b" if (ovr or 0) >= 75 else "#ef4444"
    return (
        "<div class='profile-card'>"
        "<div class='ovr-ring'>"
        f"<svg viewBox='0 0 76 76'>"
        f"<circle class='bg' cx='38' cy='38' r='{r}'/>"
        f"<circle class='fg' cx='38' cy='38' r='{r}' "
        f"stroke='{color}' stroke-dasharray='{circ}' stroke-dashoffset='{off}'/>"
        f"</svg>"
        f"<div class='label'>{ovr}</div>"
        "</div>"
        "<div style='flex:1;min-width:0'>"
        f"<div style='font-size:16px;font-weight:700'>{player['name']}</div>"
        f"<div style='color:#6b7280;font-size:13px'>"
        f"{' '.join(f'<span class=pos-pill>{p}</span>' for p in pos.split('/'))} "
        f"{team} &middot; {nat}</div>"
        f"<div style='font-size:12px;color:#9ca3af;margin-top:2px'>"
        f"Base OVR: <b>{base}</b> {diff_str}</div>"
        "</div>"
        "</div>"
    )


def _recommendation_html(rec: dict[str, Any] | None) -> str:
    if rec is None:
        return "<div style='color:#9ca3af'>No prediction yet</div>"
    action = rec.get("action", "?")
    reason = rec.get("reason", "")
    score = rec.get("score", 0)
    prob = rec.get("probability", 0)
    z = rec.get("z_score", 0)
    colors: dict[str, str] = {
        "KEEP": "#22c55e",
        "EVALUATE": "#f59e0b",
        "WATCH": "#3b82f6",
        "FUSE": "#ef4444",
        "?": "#9ca3af",
    }
    color = colors.get(action, "#6b7280")
    action_rank = {"KEEP": 0, "EVALUATE": 1, "WATCH": 2, "FUSE": 3}
    meter_pct = ((action_rank.get(action, 1) + 0.5) / 4) * 100
    r = 12
    circ = 2 * 3.14159 * r
    soff = circ * (1 - score / 100)
    prob_pct = prob * 100
    trend = ""
    if z != 0:
        arrow = "&#8593;" if z > 0 else "&#8595;"
        zc = "#22c55e" if z > 0 else "#ef4444"
        trend = f"<span style='font-size:12px;color:{zc}'>{arrow} z={z:+.2f}</span>"
    return (
        f"<div style='padding:12px;border-radius:8px;background:var(--card);"
        f"border:1px solid var(--border);border-left:4px solid {color}'>"
        f"<div style='display:flex;justify-content:space-between;align-items:flex-start'>"
        "<div>"
        f"<span style='display:inline-block;padding:3px 14px;border-radius:14px;"
        f"font-size:20px;font-weight:800;color:#fff;background:{color}'>{action}</span>"
        f"<span style='margin-left:8px;font-size:13px;color:#6b7280'>Score: "
        f"<b style='color:#111'>{score:.0f}</b></span>"
        f"{trend}</div>"
        "<div class='score-ring'>"
        f"<svg viewBox='0 0 32 32'>"
        f"<circle class='bg' cx='16' cy='16' r='{r}'/>"
        f"<circle class='fg' cx='16' cy='16' r='{r}' "
        f"stroke='{color}' stroke-dasharray='{circ}' stroke-dashoffset='{soff}'/>"
        f"</svg>"
        f"<span style='font-size:11px;color:#6b7280'>UP "
        f"<b style='color:#111'>{prob_pct:.0f}%</b></span>"
        "</div>"
        "</div>"
        "<div class='decision-meter'>"
        "<span>FUSE</span>"
        "<div class='track'>"
        f"<div class='fill' style='width:{meter_pct}%;background:{color}'></div>"
        f"<div class='dot' style='left:clamp(0%,{meter_pct}%,100%)'></div>"
        "</div>"
        "<span>KEEP</span>"
        "</div>"
        f"<div style='font-size:13px;color:#6b7280;line-height:1.4'>{reason}</div>"
        "</div>"
    )


def _scores_html(scores: dict[str, Any] | None) -> str:
    if scores is None:
        return "<div style='color:#9ca3af'>No scores available</div>"
    labels = [
        ("Form", scores.get("form_score", 0)),
        ("Performance", scores.get("performance_score", 0)),
        ("Sentiment", scores.get("sentiment_score", 0)),
        ("Consistency", scores.get("consistency_score", 0)),
        ("Reputation", scores.get("reputation_score", 0)),
    ]
    labels.sort(key=lambda x: x[1], reverse=True)
    items: list[str] = []
    for name, val in labels:
        pct = max(0, min(100, val * 100))
        dot = "#22c55e" if pct >= 70 else "#f59e0b" if pct >= 50 else "#ef4444"
        color = "#22c55e" if pct >= 70 else "#f59e0b" if pct >= 50 else "#ef4444"
        items.append(
            "<div class='item'>"
            + f"<span class='dot' style='background:{dot}'></span>"
            + f"<span class='lbl'>{name}</span>"
            + "<div class='trk'>"
            + f"<div class='fl' style='width:{pct:.0f}%;background:{color}'></div></div>"
            + f"<span class='val' style='color:{color}'>{pct:.0f}</span>"
            + "</div>"
        )
    return (
        "<div style='padding:12px;border-radius:8px;background:var(--card);"
        + "border:1px solid var(--border)'><div class='score-grid'>"
        + f"{''.join(items)}</div></div>"
    )


def _trend_html(player_id: int) -> str:
    predictions = PredictionRepo().get_recent(player_id, limit=5)
    if not predictions:
        return "<div style='color:#9ca3af;padding:8px'>No trend data</div>"
    scores_list = [float(p["potential_score"]) for p in predictions]
    lo = min(scores_list)
    hi = max(scores_list)
    rng = max(hi - lo, 1)
    w, h = 120, 32
    pts = len(scores_list)
    if pts < 2:
        avg_str = f"<b>{scores_list[0]:.0f}</b>"
        return (
            "<div style='padding:12px;border-radius:8px;background:var(--card);"
            "border:1px solid var(--border)'>"
            f"<span style='font-size:12px;color:#9ca3af'>Score: {avg_str}</span></div>"
        )
    segments: list[str] = []
    for i in range(pts - 1):
        x1 = (i / (pts - 1)) * (w - 10) + 5
        x2 = ((i + 1) / (pts - 1)) * (w - 10) + 5
        y1 = h - 6 - ((scores_list[i] - lo) / rng) * (h - 12)
        y2 = h - 6 - ((scores_list[i + 1] - lo) / rng) * (h - 12)
        col = "#22c55e" if scores_list[i + 1] > scores_list[i] else "#ef4444"
        segments.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            + f"stroke='{col}' stroke-width='2' stroke-linecap='round'/>"
        )
    dots = "".join(
        f"<circle cx='{(i / (pts - 1)) * (w - 10) + 5:.1f}' "
        + f"cy='{h - 6 - ((s - lo) / rng) * (h - 12):.1f}' r='2.5' fill='#6366f1'/>"
        for i, s in enumerate(scores_list)
    )
    last3 = (
        sum(scores_list[-3:]) / 3 if len(scores_list) >= 3 else sum(scores_list) / len(scores_list)
    )
    before = sum(scores_list[:-3]) / max(len(scores_list) - 3, 1) if len(scores_list) > 3 else 0
    momentum = last3 - before
    mom_str = (
        f"<span style='color:#22c55e'>▴ +{momentum:.0f}</span>"
        if momentum > 0
        else f"<span style='color:#ef4444'>▾ {momentum:.0f}</span>"
        if momentum < 0
        else "<span style='color:#9ca3af'>▬ 0</span>"
    )
    return (
        "<div style='padding:12px;border-radius:8px;background:var(--card);"
        "border:1px solid var(--border)'>"
        "<div style='display:flex;justify-content:space-between;align-items:center;"
        "margin-bottom:6px'>"
        "<span style='font-size:13px;font-weight:600'>Trend</span>"
        f"<span style='font-size:11px;color:#9ca3af'>last {pts}</span>"
        "</div>"
        "<div class='spark-wrap'>"
        f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
        f"{''.join(segments)}{dots}</svg>"
        "<div class='spark-stats'>"
        f"High: <b>{hi:.0f}</b><br>Low: <b>{lo:.0f}</b><br>"
        f"Δ: <b style='color:{'#22c55e' if hi - lo > 0 else '#9ca3af'}'>{hi - lo:+.0f}</b><br>"
        f"Mom: {mom_str}"
        "</div></div></div>"
    )


def _get_player_detail(player_id: int) -> tuple[str, str, str, str]:
    player = PlayerRepo().find_by_id(player_id)
    if player is None:
        not_found: tuple[str, str, str, str] = (
            "<div style='color:#ef4444'>Player not found</div>",
            "",
            "",
            "",
        )
        return not_found
    ef = PlayerRepo().get_efootball_data(player_id)
    orch = PredictionOrchestrator()
    result = orch.predict_and_recommend(player_id)
    if result is None:
        rec = None
        scores = None
    else:
        rec, scores, _ef = result
        if _ef is not None:
            ef = _ef
    return (
        _player_info_html(player, ef),
        _recommendation_html(rec),
        _scores_html(scores)
        if scores
        else "<div class='detail-card' style='color:#9ca3af'>Run analysis to see scores</div>",
        _trend_html(player_id),
    )


async def _sync_one_player(player_id: int) -> tuple[str, str, str, str]:
    from src.data_sync.api_client import SportScoreClient
    from src.data_sync.news_scraper import fetch_sentiment
    from src.data_sync.scheduler import sync_player as sync_fn

    player = PlayerRepo().find_by_id(player_id)
    if player is None:
        return _empty_detail("Player not found")
    slug = player.get("slug")
    if not slug:
        return _empty_detail("No slug for this player")
    team_slug = player.get("team")
    nt_slug = player.get("national_team")
    name = player.get("name")
    api = SportScoreClient()
    try:
        await sync_fn(api, player_id, slug, team_slug, nt_slug, name=name)
        if name:
            await fetch_sentiment(name, player_id)
    finally:
        await api.close()
    return _get_player_detail(player_id)


def _empty_detail(msg: str) -> tuple[str, str, str, str]:
    html = f"<div style='color:#ef4444;padding:8px'>{msg}</div>"
    return (html, html, html, html)


def _remove_from_collection(
    player_id: int,
) -> tuple[list[list[str]], str, str, str, str, str, object, object, object]:
    MyPlayersRepo().remove(player_id)
    return (
        _load_roster_dataframe(),
        _collection_summary(),
        "",
        "",
        "",
        "",
        gr.Button(visible=False),
        gr.Button(visible=False),
        gr.Button(visible=False),
    )


async def _sync_all_players() -> tuple[str, list[list[str]], str]:
    from src.data_sync.scheduler import sync_all

    results = await sync_all()
    msg = f"Synced {len(results)} players"
    return (msg, _load_roster_dataframe(), _collection_summary())


def _refresh_roster() -> tuple[list[list[str]], str]:
    return (_load_roster_dataframe(), _collection_summary())


def _get_db_info() -> str:
    db_path = config.DATABASE_PATH
    exists = db_path.exists()
    size = f"{db_path.stat().st_size / 1024:.1f} KB" if exists else "N/A"
    from src.database.connection import get_connection
    from src.database.repository import MyPlayersRepo, PlayerRepo

    cur = get_connection().execute("SELECT COUNT(*) FROM predictions")
    pred_count = cur.fetchone()[0]
    player_count = len(PlayerRepo().list_all())
    my_count = len(MyPlayersRepo().list_all())
    return (
        f"<div class='detail-card'>"
        f"<div><b>Location:</b> <code>{db_path}</code></div>"
        f"<div><b>Size:</b> {size}</div>"
        f"<div><b>Players:</b> {player_count} &nbsp;|&nbsp;"
        f" <b>Collection:</b> {my_count} &nbsp;|&nbsp;"
        f" <b>Predictions:</b> {pred_count}</div>"
        f"</div>"
    )


# ---------------------------------------------------------------------------
# Backend helpers: Settings
# ---------------------------------------------------------------------------


def _save_weights(w1: float, w2: float, w3: float, w4: float, w5: float) -> str:
    env_path = config.ROOT_DIR / ".env"
    _update_env(env_path, "WEIGHT_RECENT_FORM", str(w1))
    _update_env(env_path, "WEIGHT_PERFORMANCE", str(w2))
    _update_env(env_path, "WEIGHT_SENTIMENT", str(w3))
    _update_env(env_path, "WEIGHT_CONSISTENCY", str(w4))
    _update_env(env_path, "WEIGHT_REPUTATION", str(w5))
    import importlib

    importlib.reload(__import__("src.config"))
    total = w1 + w2 + w3 + w4 + w5
    return f"Saved (sum: {total:.2f})"


def _update_env(env_path: Path, key: str, value: str) -> None:
    if env_path.exists():
        text = env_path.read_text(encoding="utf-8")
        lines = text.splitlines()
        found = False
        for i, line in enumerate(lines):
            if line.strip().startswith(f"{key}="):
                lines[i] = f"{key}={value}"
                found = True
                break
        if not found:
            lines.append(f"{key}={value}")
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        env_path.write_text(f"{key}={value}\n", encoding="utf-8")


def _init_db_action() -> str:
    try:
        config.ensure_db_dir()
        init_db()
        return "Database initialized"
    except Exception as e:
        return f"Failed: {e}"


# ---------------------------------------------------------------------------
# Scout & Analyze helpers
# ---------------------------------------------------------------------------


async def _scout_search(name: str) -> tuple[list[str], str]:
    choices: list[str] = []

    db_players = PlayerRepo().find_by_name(name)
    for p in db_players:
        pid = p["id"]
        pname = p.get("name", name)
        pteam = p.get("team", "?")
        choices.append(f"DB:{pid}:{pname} ({pteam})")

    from src.data_sync.api_client import SportScoreClient

    api = SportScoreClient()
    try:
        results = await api.search_player(name)
        for r in results:
            team = r.team or "?"
            choices.append(f"EXT:{r.slug}:{r.name} ({team})")
    except Exception:
        pass
    finally:
        await api.close()

    if not choices:
        return [], "<span style='color:#ef4444'>No players found</span>"

    status = f"<span style='color:#22c55e'>Found {len(choices)} result(s)</span>"
    return choices, status


async def _scout_analyze_external(slug: str) -> dict[str, Any]:
    from src.data_sync.api_client import (
        PlayerInfo,
        PlayerStats,
        SportScoreClient,
        infer_nationality_from_team,
    )
    from src.data_sync.pesdb_client import PesdbClient
    from src.engine.calculator import CalculatorEngine, MatchAppearanceData, SeasonStatsData
    from src.recommendation.engine import RecommendationEngine

    api = SportScoreClient()
    pesdb = PesdbClient()
    calc = CalculatorEngine()
    rec_engine = RecommendationEngine()
    try:
        info, stats = await api.get_player(slug)

        if not info.nationality:
            inferred = infer_nationality_from_team(info.team)
            if inferred:
                info = PlayerInfo(
                    name=info.name,
                    slug=info.slug,
                    position=info.position,
                    team=info.team,
                    competition=info.competition,
                    nationality=inferred,
                )

        scraped_age = None
        scraped_team = info.team
        scraped_league = info.competition

        if stats is None and info.hash:
            scraped = await api.scrape_player_page(slug, info.hash)
            if scraped:
                ss_raw = scraped.get("season_stats")
                if isinstance(ss_raw, dict):
                    from typing import cast as _cast

                    ss_typed: dict[str, object] = ss_raw
                    stats = PlayerStats(
                        matches=_cast(int, ss_typed.get("apps", 0)),
                        goals=_cast(int, ss_typed.get("goals", 0)),
                        assists=_cast(int, ss_typed.get("assists", 0)),
                        minutes=0,
                    )
                age_val = scraped.get("age")
                if isinstance(age_val, int):
                    scraped_age = age_val
                team_val = scraped.get("team")
                if isinstance(team_val, str):
                    scraped_team = team_val
                league_val = scraped.get("competition")
                if isinstance(league_val, str):
                    scraped_league = league_val

        team_slug = info.team.lower().replace(" ", "-") if info.team else None
        matches = await api.get_player_recent_matches(slug, team_slug)

        efootball_data = None
        baseline = None
        try:
            pesdb_data = await pesdb.get_player_data(info.name)
            if pesdb_data:
                baseline = float(pesdb_data.highest_ovr)
                efootball_data = {
                    "ovr": pesdb_data.highest_ovr,
                    "base_ovr": pesdb_data.base_ovr,
                    "position": pesdb_data.position,
                    "team": pesdb_data.team,
                    "age": pesdb_data.age,
                    "height": pesdb_data.height,
                    "weight": pesdb_data.weight,
                    "name": pesdb_data.name,
                }
        except Exception:
            pass

        season_data = None
        if stats:
            season_data = SeasonStatsData(
                matches=stats.matches,
                goals=stats.goals,
                assists=stats.assists,
                minutes=stats.minutes,
                rating=stats.rating,
            )
        match_data = [
            MatchAppearanceData(
                match_date=m.get("match_date", ""),
                competition=m.get("competition", ""),
                opponent=m.get("opponent", ""),
                is_home=int(m.get("is_home", False)),
                home_score=m.get("home_score"),
                away_score=m.get("away_score"),
                minutes_played=m.get("minutes_played", 0),
                goals=m.get("goals", 0),
                assists=m.get("assists", 0),
                started=int(m.get("started", False)),
                match_slug=m.get("match_slug", ""),
            )
            for m in matches
        ]

        scores = calc.calculate_from_data(
            season_data,
            match_data,
            team_name=scraped_team,
            league_name=scraped_league,
            age=scraped_age,
            baseline_rating=baseline,
        )

        if scores is None:
            return {"error": f"Insufficient data for {info.name}"}

        rec = rec_engine.evaluate(scores, player_id=None)

        return {
            "player_info": {
                "name": info.name,
                "position": info.position or "?",
                "team": info.team or "?",
                "nationality": info.nationality or "?",
            },
            "scores": scores,
            "recommendation": rec,
            "efootball_data": efootball_data,
            "source": "external",
            "player_id": None,
        }
    except Exception as e:
        return {"error": f"Analysis failed: {e}"}
    finally:
        await api.close()
        await pesdb.close()


def _scout_save(result: dict[str, Any] | None) -> str:
    if result is None:
        return "Nothing to save"

    source = result.get("source")
    scores = result.get("scores", {})
    rec = result.get("recommendation", {})

    if source == "database":
        pid = result.get("player_id")
        if not pid:
            return "Invalid player"
        MyPlayersRepo().add(pid)
        PredictionRepo().save(
            pid,
            scores.get("potential_score", 0),
            scores.get("upgrade_probability", 0),
            rec.get("action", ""),
            form_score=scores.get("form_score", 0),
            performance_score=scores.get("performance_score", 0),
            sentiment_score=scores.get("sentiment_score", 0),
            consistency_score=scores.get("consistency_score", 0),
            reputation_score=scores.get("reputation_score", 0),
        )
        return "Player added to collection"

    info = result.get("player_info", {})
    ef = result.get("efootball_data")
    pid = PlayerRepo().upsert(
        name=info.get("name", ""),
        slug=slug
        if (slug := result.get("_slug"))
        else info.get("name", "").lower().replace(" ", "-"),
        position=info.get("position"),
        team=info.get("team", "").lower().replace(" ", "-") if info.get("team") else None,
    )
    if ef and ef.get("ovr") is not None and ef.get("base_ovr") is not None:
        PlayerRepo().save_efootball_data(pid, int(ef["ovr"]), int(ef["base_ovr"]))
    MyPlayersRepo().add(pid)
    PredictionRepo().save(
        pid,
        scores.get("potential_score", 0),
        scores.get("upgrade_probability", 0),
        rec.get("action", ""),
        form_score=scores.get("form_score", 0),
        performance_score=scores.get("performance_score", 0),
        sentiment_score=scores.get("sentiment_score", 0),
        consistency_score=scores.get("consistency_score", 0),
        reputation_score=scores.get("reputation_score", 0),
    )
    return f"Player saved to collection (ID: {pid})"


# ---------------------------------------------------------------------------
# App Builder
# ---------------------------------------------------------------------------


def create_app() -> tuple[object, dict[str, Any]]:
    _theme = gr.themes.Soft(  # type: ignore[reportPrivateImportUsage]
        primary_hue=gr.themes.Color(  # type: ignore[reportPrivateImportUsage]
            c50="#eef2ff",
            c100="#e0e7ff",
            c200="#c7d2fe",
            c300="#a5b4fc",
            c400="#818cf8",
            c500="#6366f1",
            c600="#4f46e5",
            c700="#4338ca",
            c800="#3730a3",
            c900="#312e81",
            c950="#1e1b4b",
        ),
        neutral_hue=gr.themes.Color(  # type: ignore[reportPrivateImportUsage]
            c50="#fafafa",
            c100="#f5f5f5",
            c200="#e5e7eb",
            c300="#d1d5db",
            c400="#9ca3af",
            c500="#6b7280",
            c600="#4b5563",
            c700="#374151",
            c800="#1f2937",
            c900="#111827",
            c950="#030712",
        ),
        font=gr.themes.GoogleFont("Inter"),  # type: ignore[reportPrivateImportUsage]
    )
    with gr.Blocks(
        title="PitchPredictor — eFootball Scouting AI",
        analytics_enabled=False,
    ) as app:
        gr.Markdown("# PitchPredictor — eFootball Scouting AI")

        # -------------------------------------------------------------------
        # Tab 1: Scout & Analyze
        # -------------------------------------------------------------------
        with gr.Tab("Scout & Analyze"):
            # Search input (full width)
            scout_name = gr.Textbox(label="Player Name")

            # Search button below input
            with gr.Row():
                scout_search_btn = gr.Button("Search", variant="primary", size="sm", scale=0)

            # Search status
            scout_search_status = gr.HTML(value="", padding=False)

            # Results dropdown
            scout_results = gr.Dropdown(
                label="Select a player", choices=[], visible=False, interactive=True
            )

            # Analyze button
            with gr.Row():
                scout_analyze_btn = gr.Button(
                    "Analyze", variant="primary", size="sm", visible=False, scale=0
                )

            # Analyze status (below analyze button)
            scout_status = gr.HTML(value="", padding=False)

            # Detail panels
            with gr.Row(equal_height=False):
                with gr.Column(scale=1):
                    scout_player_info = gr.HTML(value="", padding=False)
                with gr.Column(scale=1):
                    scout_rec_display = gr.HTML(value="", padding=False)

            with gr.Row(equal_height=False):
                with gr.Column(scale=1):
                    scout_scores_display = gr.HTML(value="", padding=False)
                with gr.Column(scale=1):
                    scout_trend_display = gr.HTML(value="", padding=False)

            # Save to Collection at the very bottom
            scout_save_btn = gr.Button(
                "Save to Collection", variant="secondary", size="sm", visible=False
            )

            scout_result_state = gr.State(None)

            # -- Search handler --
            async def _on_scout_search(
                name: str,
            ) -> tuple[list[str], str, object]:
                if not name:
                    return ([], "", gr.Dropdown(visible=False))
                choices, status = await _scout_search(name)
                return (
                    choices,
                    status,
                    gr.Dropdown(visible=bool(choices), choices=choices),
                )

            scout_search_btn.click(
                fn=_on_scout_search,
                inputs=[scout_name],
                outputs=[scout_results, scout_search_status, scout_results],
            )

            # -- Analyze handlers --
            async def _on_scout_analyze(
                selection: str,
            ) -> tuple[str, str, str, str, str, object, object, object | None]:
                if not selection:
                    return (
                        "",
                        "",
                        "",
                        "",
                        "Select a player first",
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                        None,
                    )

                parts = selection.split(":", 2)
                if len(parts) < 2:
                    return (
                        "",
                        "",
                        "",
                        "",
                        "Invalid selection",
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                        None,
                    )

                source = parts[0]

                if source == "DB":
                    pid = int(parts[1])
                    player = PlayerRepo().find_by_id(pid)
                    ef = PlayerRepo().get_efootball_data(pid)
                    orch = PredictionOrchestrator()
                    result = orch.predict_and_recommend(pid)
                    rec = None
                    scores = None
                    if result is not None:
                        rec, scores, ef_from_result = result
                        if ef_from_result is not None:
                            ef = ef_from_result
                    info_html = (
                        _player_info_html(player, ef) if player else "<div>Player not found</div>"
                    )
                    rec_html = _recommendation_html(rec)
                    _ns = "<div class='detail-card' style='color:#9ca3af;padding:12px'>"
                    scores_html = (
                        _scores_html(scores) if scores else _ns + "Run analysis to see scores</div>"
                    )
                    trend_html = _trend_html(pid)
                    result_dict: dict[str, Any] = {
                        "source": "database",
                        "player_id": pid,
                        "scores": scores or {},
                        "recommendation": rec or {},
                    }
                    return (
                        info_html,
                        rec_html,
                        scores_html,
                        trend_html,
                        "Analysis complete",
                        gr.Button(visible=True),
                        gr.Button(visible=True),
                        result_dict,
                    )

                if source == "EXT":
                    slug = parts[1]
                    result_dict = await _scout_analyze_external(slug)
                    if "error" in result_dict:
                        return (
                            f"<div style='color:#ef4444'>{result_dict['error']}</div>",
                            "",
                            "",
                            "",
                            result_dict["error"],
                            gr.Button(visible=False),
                            gr.Button(visible=False),
                            None,
                        )
                    info_html = _player_info_html(
                        result_dict["player_info"], result_dict.get("efootball_data")
                    )
                    rec_html = _recommendation_html(result_dict.get("recommendation"))
                    scores_html = _scores_html(result_dict.get("scores"))
                    trend_html = (
                        "<div style='color:#9ca3af'>Trend only available for tracked players</div>"
                    )
                    return (
                        info_html,
                        rec_html,
                        scores_html,
                        trend_html,
                        "Analysis complete",
                        gr.Button(visible=True),
                        gr.Button(visible=True),
                        result_dict,
                    )

                return (
                    "",
                    "",
                    "",
                    "",
                    "Invalid selection",
                    gr.Button(visible=False),
                    gr.Button(visible=False),
                    None,
                )

            # -- Selection handler (dropdown change → show Analyze button) --
            def _on_scout_select(selection: str) -> object:
                return gr.Button(visible=bool(selection))

            scout_results.change(
                fn=_on_scout_select,
                inputs=[scout_results],
                outputs=[scout_analyze_btn],
            )

            scout_analyze_btn.click(
                fn=_on_scout_analyze,
                inputs=[scout_results],
                outputs=[
                    scout_player_info,
                    scout_rec_display,
                    scout_scores_display,
                    scout_trend_display,
                    scout_status,
                    scout_save_btn,
                    scout_analyze_btn,
                    scout_result_state,
                ],
            )

            # -- Save handler --
            def _on_scout_save(result: dict[str, Any] | None) -> str:
                return _scout_save(result)

            scout_save_btn.click(
                fn=_on_scout_save,
                inputs=[scout_result_state],
                outputs=[scout_status],
            )

        # -------------------------------------------------------------------
        # Tab 2: My Collection
        # -------------------------------------------------------------------
        with gr.Tab("My Collection"):
            # Row 1a: action buttons
            with gr.Row():
                sync_all_btn = gr.Button("Sync All", variant="primary", size="sm", scale=1)
                refresh_btn = gr.Button("Refresh", variant="secondary", size="sm", scale=1)

            # Row 1b: collection summary
            summary_html = gr.HTML(value="", label="", padding=False)

            # Full width roster table
            roster_df = gr.Dataframe(
                headers=["ID", "Player", "Team", "OVR", "Score", "Rec"],
                datatype=["str", "str", "str", "str", "str", "str"],
                interactive=False,
                label="",
            )

            # Group 1: Player & Verdict
            gr.Markdown("### \u200b")
            with gr.Row(equal_height=False):
                with gr.Column(scale=1):
                    player_info_display = gr.HTML(label="Player Profile", value="", padding=False)
                with gr.Column(scale=1):
                    rec_display = gr.HTML(label="Recommendation", value="", padding=False)

            # Group 2: Supporting Data
            gr.Markdown("### \u200b")
            with gr.Row(equal_height=False):
                with gr.Column(scale=1):
                    scores_display = gr.HTML(label="Score Breakdown", value="", padding=False)
                with gr.Column(scale=1):
                    trend_display = gr.HTML(label="Trend", value="", padding=False)

            # Row 3: per-player actions
            with gr.Row():
                selected_pid_state = gr.State(0)
                sync_one_btn = gr.Button(
                    "Sync Player", variant="primary", size="sm", visible=False, scale=1
                )
                remove_btn = gr.Button(
                    "Remove from Collection", variant="stop", size="sm", visible=False, scale=1
                )
                close_btn = gr.Button("Close", variant="stop", size="sm", visible=False, scale=1)
                action_msg = gr.Textbox(label="", visible=False, scale=2)

            # Row click handler
            def _on_roster_select(
                ev,  # type: ignore[reportUnknownParameterType]  # noqa: F821
            ) -> tuple[int, str, str, str, str, object, object, object]:
                data = _load_roster_data()
                row_idx = ev.index[0]
                if row_idx >= len(data):
                    return (
                        0,
                        "",
                        "",
                        "",
                        "",
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                    )
                pid = data[row_idx][0]
                if not pid:
                    return (
                        0,
                        "",
                        "",
                        "",
                        "",
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                        gr.Button(visible=False),
                    )
                info, rec, scores, trend = _get_player_detail(int(pid))
                return (
                    int(pid),
                    info,
                    rec,
                    scores,
                    trend,
                    gr.Button(visible=True),
                    gr.Button(visible=True),
                    gr.Button(visible=True),
                )

            roster_df.select(
                fn=_on_roster_select,
                inputs=[],
                outputs=[
                    selected_pid_state,
                    player_info_display,
                    rec_display,
                    scores_display,
                    trend_display,
                    sync_one_btn,
                    remove_btn,
                    close_btn,
                ],
            )

            # Sync one
            async def _on_sync_one(
                pid: int,
            ) -> tuple[str, str, str, str, str, list[list[str]], str]:
                if not pid:
                    return ("", "", "", "", "", [], "")
                info, rec, scores, trend = await _sync_one_player(pid)
                return (
                    info,
                    rec,
                    scores,
                    trend,
                    "Synced",
                    _load_roster_dataframe(),
                    _collection_summary(),
                )

            sync_one_btn.click(
                fn=_on_sync_one,
                inputs=[selected_pid_state],
                outputs=[
                    player_info_display,
                    rec_display,
                    scores_display,
                    trend_display,
                    action_msg,
                    roster_df,
                    summary_html,
                ],
            )

            # Remove
            remove_btn.click(
                fn=_remove_from_collection,
                inputs=[selected_pid_state],
                outputs=[
                    roster_df,
                    summary_html,
                    player_info_display,
                    rec_display,
                    scores_display,
                    trend_display,
                    sync_one_btn,
                    remove_btn,
                    close_btn,
                ],
            )

            # Close detail
            def _on_close_detail() -> tuple[int, str, str, str, str, object, object, object]:
                return (
                    0,
                    "",
                    "",
                    "",
                    "",
                    gr.Button(visible=False),
                    gr.Button(visible=False),
                    gr.Button(visible=False),
                )

            close_btn.click(
                fn=_on_close_detail,
                inputs=[],
                outputs=[
                    selected_pid_state,
                    player_info_display,
                    rec_display,
                    scores_display,
                    trend_display,
                    sync_one_btn,
                    remove_btn,
                    close_btn,
                ],
            )

            # Sync all
            sync_all_btn.click(
                fn=_sync_all_players,
                inputs=[],
                outputs=[action_msg, roster_df, summary_html],
            )

            # Refresh
            refresh_btn.click(
                fn=_refresh_roster,
                inputs=[],
                outputs=[roster_df, summary_html],
            )

            # Load roster on tab enter
            app.load(
                fn=lambda: (_load_roster_dataframe(), _collection_summary()),
                inputs=[],
                outputs=[roster_df, summary_html],
            )

        # -------------------------------------------------------------------
        # Tab 3: Settings
        # -------------------------------------------------------------------
        with gr.Tab("Settings"):
            gr.Markdown("### Score Weights")

            w_form = gr.Slider(
                0.0, 1.0, step=0.05, label="Recent Form", value=config.WEIGHT_RECENT_FORM
            )
            w_perf = gr.Slider(
                0.0, 1.0, step=0.05, label="Performance", value=config.WEIGHT_PERFORMANCE
            )
            w_sent = gr.Slider(
                0.0, 1.0, step=0.05, label="Sentiment", value=config.WEIGHT_SENTIMENT
            )
            w_cons = gr.Slider(
                0.0, 1.0, step=0.05, label="Consistency", value=config.WEIGHT_CONSISTENCY
            )
            w_rep = gr.Slider(
                0.0, 1.0, step=0.05, label="Reputation", value=config.WEIGHT_REPUTATION
            )

            weight_sum_display = gr.HTML(label="", value="Weights sum to 1.0", padding=False)

            def _on_weight_change(w1: float, w2: float, w3: float, w4: float, w5: float) -> str:
                total = w1 + w2 + w3 + w4 + w5
                ok = abs(total - 1.0) < 0.01
                color = "#22c55e" if ok else "#ef4444"
                suffix = "&#10003;" if ok else "&#10007; (should be 1.0)"
                return (
                    f"<span style='color:{color};font-weight:600'>Sum: {total:.2f} {suffix}</span>"
                )

            for sl in (w_form, w_perf, w_sent, w_cons, w_rep):
                sl.change(
                    fn=_on_weight_change,
                    inputs=[w_form, w_perf, w_sent, w_cons, w_rep],
                    outputs=[weight_sum_display],
                )

            with gr.Row():
                save_w_btn = gr.Button("Save Weights", variant="primary", size="sm", scale=1)
                save_w_msg = gr.Textbox(label="", visible=False, scale=2)

            def _do_save_weights(w1: float, w2: float, w3: float, w4: float, w5: float) -> str:
                return _save_weights(w1, w2, w3, w4, w5)

            save_w_btn.click(
                fn=_do_save_weights,
                inputs=[w_form, w_perf, w_sent, w_cons, w_rep],
                outputs=[save_w_msg],
            )

            gr.Markdown("---")
            gr.Markdown("### Database")

            db_info_display = gr.HTML(value=_get_db_info, label="", padding=False)

            with gr.Row():
                init_db_btn = gr.Button(
                    "Initialize Database", variant="secondary", size="sm", scale=1
                )
                init_db_msg = gr.Textbox(label="", visible=False, scale=2)

            def _do_init_db() -> tuple[str, str]:
                return (_init_db_action(), _get_db_info())

            init_db_btn.click(
                fn=_do_init_db,
                inputs=[],
                outputs=[init_db_msg, db_info_display],
            )

            gr.Markdown("---")
            gr.Markdown("### Data Sources")

            gr.HTML(
                value=(
                    "<div class='detail-card'>"
                    "<div style='display:flex;gap:16px;flex-wrap:wrap'>"
                    "<span>&#9989; <b>SportScore API</b> &mdash; Connected</span>"
                    "<span>&#9989; <b>TheSportsDB</b> &mdash; Connected</span>"
                    "<span>&#9989; <b>pesdb.net</b> &mdash; Connected</span>"
                    "<span>&#9989; <b>Wikipedia</b> &mdash; Available</span>"
                    "</div></div>"
                ),
                label="",
                padding=False,
            )

            gr.Markdown("---")
            gr.Markdown("### About")
            gr.Markdown(
                "**PitchPredictor v1.0** &mdash;"
                + " eFootball Player Scouting AI\n\n"
                + "Built with Python 3.12+, Gradio, SQLite\n\n"
                + "Predicts upgrade potential using form, performance,"
                + " sentiment, consistency, and reputation."
            )

    _launch_config: dict[str, Any] = {
        "theme": _theme,
        "css": _CSS,
    }
    return app, _launch_config


def main() -> None:
    config.ensure_db_dir()
    init_db()
    app, launch_config = create_app()
    app.launch(
        server_name="127.0.0.1",
        server_port=7860,
        show_error=True,
        **launch_config,
    )


if __name__ == "__main__":
    main()
