import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from src.core.orchestrator import PredictionOrchestrator
from src.data_sync.api_client import (
    SportScoreClient,
    infer_nationality_from_team,
    resolve_national_team_slug,
)
from src.data_sync.news_scraper import fetch_sentiment
from src.data_sync.pesdb_client import PesdbClient
from src.database.repository import MatchAppearanceRepo, PlayerRepo, SeasonStatsRepo

logger = logging.getLogger(__name__)

player_repo = PlayerRepo()
stats_repo = SeasonStatsRepo()
match_repo = MatchAppearanceRepo()
_orchestrator = PredictionOrchestrator()


async def sync_player(
    api: SportScoreClient,
    player_id: int,
    slug: str,
    team_slug: str | None = None,
    national_team_slug: str | None = None,
    player_hash: str | None = None,
    name: str | None = None,
) -> str | None:
    info, stats = await api.get_player(slug, player_hash)
    if not team_slug and info.team:
        team_slug = info.team.lower().replace(" ", "-")

    fresh_nationality = info.nationality
    fresh_nt_slug = resolve_national_team_slug(fresh_nationality)

    if not fresh_nt_slug and info.team:
        inferred = infer_nationality_from_team(info.team)
        if inferred:
            fresh_nationality = inferred
            fresh_nt_slug = resolve_national_team_slug(
                None, team_slug=info.team.lower().replace(" ", "-")
            )

    if fresh_nt_slug and fresh_nt_slug != national_team_slug:
        national_team_slug = fresh_nt_slug
        player_repo.update_nationality_and_team(player_id, fresh_nationality, national_team_slug)

    if stats is None and player_hash:
        scraped = await api.scrape_player_page(slug, player_hash)
        if scraped:
            ss_raw = scraped.get("season_stats")
            if isinstance(ss_raw, dict):
                ss: dict[str, object] = ss_raw
                from typing import cast

                stats_repo.upsert(
                    player_id=player_id,
                    competition=info.competition or "",
                    team=info.team or "",
                    matches=cast(int, ss.get("apps", 0)),
                    goals=cast(int, ss.get("goals", 0)),
                    assists=cast(int, ss.get("assists", 0)),
                    minutes=0,
                    rating=0,
                    shots=0,
                    shots_on_target=0,
                    passes=0,
                    passes_accuracy=0,
                    tackles=0,
                    interceptions=0,
                    dribbles=0,
                    key_passes=0,
                )
            ml_raw = scraped.get("match_log")
            if isinstance(ml_raw, list):
                bulk_matches: list[dict[str, object]] = ml_raw
                from typing import cast as _cast

                match_repo.bulk_upsert(player_id, _cast("list[dict[str, Any]]", bulk_matches))

    if stats:
        stats_repo.upsert(
            player_id=player_id,
            competition=info.competition or "",
            team=info.team or "",
            matches=stats.matches,
            goals=stats.goals,
            assists=stats.assists,
            minutes=stats.minutes,
            rating=stats.rating,
            shots=stats.shots,
            shots_on_target=stats.shots_on_target,
            passes=stats.passes,
            passes_accuracy=stats.passes_accuracy,
            tackles=stats.tackles,
            interceptions=stats.interceptions,
            dribbles=stats.dribbles,
            key_passes=stats.key_passes,
        )

    matches = await api.get_player_recent_matches(slug, team_slug)
    if matches:
        match_repo.bulk_upsert(player_id, matches)

    if national_team_slug:
        nt_matches = await api.get_player_recent_matches(slug, national_team_slug)
        if nt_matches:
            match_repo.bulk_upsert(player_id, nt_matches)

    if name is None:
        p = player_repo.find_by_id(player_id)
        if p:
            name = p.get("name")
    if name:
        pesdb = PesdbClient()
        try:
            pesdb_data = await pesdb.get_player_data(name)
            if pesdb_data:
                player_repo.save_efootball_data(
                    player_id, pesdb_data.highest_ovr, pesdb_data.base_ovr
                )
        except Exception:
            logger.debug("eFootball data fetch failed for %s", name)
        finally:
            await pesdb.close()

    return team_slug


async def sync_all() -> list[dict[str, Any]]:
    api = SportScoreClient()
    sem = asyncio.Semaphore(3)
    try:
        rows = player_repo.list_all()
        results: list[dict[str, Any]] = []

        async def _sync_one(row: dict[str, Any]) -> dict[str, Any]:
            async with sem:
                pid, name, slug, team = row["id"], row["name"], row["slug"], row["team"]
                national_team = row["national_team"]
                if not slug:
                    return {"name": name, "rec": "N/A"}
                try:
                    await sync_player(api, pid, slug, team, national_team, name=name)
                    await fetch_sentiment(name, pid)
                    result = _orchestrator.predict_and_recommend(pid)
                    if result is None:
                        return {"name": name, "rec": "N/A"}
                    rec, _scores, _ef = result
                    return {"name": name, "rec": rec["action"]}
                except Exception as e:
                    logger.exception("Error syncing %s", name)
                    return {"name": name, "rec": f"ERROR: {e}"}

        result_lists = await asyncio.gather(*[_sync_one(r) for r in rows])
        results.extend(result_lists)
        return results
    finally:
        await api.close()


async def start_scheduler(hour: int, minute: int) -> None:
    logger.info("Scheduler started, will sync daily at %02d:%02d", hour, minute)
    while True:
        now = datetime.now()
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        delay = (target - now).total_seconds()
        logger.info("Next sync at %s (in %d seconds)", target.isoformat(), int(delay))
        await asyncio.sleep(delay)
        try:
            results = await sync_all()
            for r in results:
                logger.info("  %s: %s", r["name"], r["rec"])
        except Exception as e:
            logger.exception("Scheduled sync failed: %s", e)
