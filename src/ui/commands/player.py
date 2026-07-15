from src.core.orchestrator import PredictionOrchestrator
from src.data_sync.api_client import (
    PlayerInfo,
    SportScoreClient,
    infer_nationality_from_team,
    resolve_national_team_slug,
)
from src.data_sync.news_scraper import fetch_sentiment
from src.data_sync.scheduler import sync_player
from src.database.models import init_db
from src.database.repository import PlayerRepo
from src.ui.output import print_error, print_info, print_table, spinner
from src.ui.presenter import format_prediction
from src.ui.selector import select_from_api

player_repo = PlayerRepo()
orchestrator = PredictionOrchestrator()


async def add_cmd(name: str, slug: str | None = None) -> None:
    init_db()
    api = SportScoreClient()
    try:
        if slug:
            resolved_slug = slug
            resolved_name = name
            position: str | None = None
            team_slug: str | None = None
            nt_slug: str | None = None
            team_name: str | None = None
        else:
            results = await api.search_player(name)
            if not results:
                print_error(f"No players found matching '{name}'")
                return

            selected = select_from_api(results)
            if selected is None:
                return

            resolved_name = selected.name
            resolved_slug = selected.slug
            position = selected.position
            team_name = selected.team
            team_slug = team_name.lower().replace(" ", "-") if team_name else None
            nt_slug = resolve_national_team_slug(selected.nationality)

        info, _stats = await api.get_player(resolved_slug)

        if slug and info.nationality and not nt_slug:
            nt_slug = resolve_national_team_slug(info.nationality)

        if not info.nationality:
            inferred = infer_nationality_from_team(info.team or team_name)
            if inferred:
                info = PlayerInfo(
                    name=info.name,
                    slug=info.slug,
                    position=info.position,
                    team=info.team,
                    competition=info.competition,
                    nationality=inferred,
                )
                nt_slug = resolve_national_team_slug(
                    None, team_slug=inferred.lower().replace(" ", "-")
                )

        pid = player_repo.upsert(
            name=resolved_name,
            slug=resolved_slug,
            position=position or info.position,
            team=team_slug,
            league=info.competition,
            nationality=info.nationality,
            national_team=nt_slug,
        )

        with spinner("Syncing player data..."):
            await sync_player(api, pid, resolved_slug, team_slug, nt_slug, name=resolved_name)
            await fetch_sentiment(resolved_name, pid)
        result = orchestrator.predict_and_recommend(pid)

        print_info(f"Added: {resolved_name} (ID: {pid}) — {position or info.position or '?'}")
        if nt_slug:
            print_info(f"  National Team: {info.nationality or nt_slug}")
        if result:
            rec, scores, ef = result
            format_prediction(resolved_name, rec, result={"scores": scores, "efootball_data": ef})
    finally:
        await api.close()


def list_cmd() -> None:
    init_db()
    players = player_repo.list_all()
    if not players:
        print_info("No players tracked yet.")
        return
    headers = ["ID", "Name", "Slug", "Team", "Position"]
    rows = [
        [
            str(p["id"]),
            p["name"][:24],
            (p["slug"] or "")[:24],
            (p["team"] or "")[:19],
            (p["position"] or "")[:9],
        ]
        for p in players
    ]
    print_table(headers, rows)
