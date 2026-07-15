from typing import Any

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
from src.database.repository import MyPlayersRepo, PlayerRepo
from src.guest.analyzer import GuestAnalyzer
from src.resolver import PlayerResolver, format_player_label
from src.ui.output import print_error, print_info
from src.ui.presenter import format_prediction

player_repo = PlayerRepo()
orchestrator = PredictionOrchestrator()


async def search_cmd(name: str) -> None:
    init_db()
    resolver = PlayerResolver()
    try:
        resolved = await resolver.resolve(name)
        if resolved is None:
            return

        print_info(f"{format_player_label(resolved)}")

        db_player = _check_db_player(resolved.name)

        while True:
            print_info("What would you like to do?")
            actions = ["[0] Add player to collection"]
            actions.append("[1] Analyze as guest")
            if db_player:
                actions.append("[2] Track in roster")
                actions.append("[3] Sync data & predict")
                actions.append("[4] Get prediction")
            actions.append("[q] Cancel")

            for a in actions:
                print_info(f"  {a}")

            choice = input("\nEnter choice: ").strip().lower()

            if choice == "q" or choice == "":
                print_info("Cancelled.")
                return

            if choice == "0":
                if db_player:
                    MyPlayersRepo().add(db_player["id"])
                    print_info(f"Tracked: {db_player['name']} (ID: {db_player['id']})")
                else:
                    pid = await _add_player_by_name(resolved.name)
                    if pid is not None:
                        db_player = player_repo.find_by_id(pid)
                return

            if choice == "1":
                analyzer = GuestAnalyzer()
                try:
                    result = await analyzer.analyze(resolved.name)
                    if "error" in result:
                        print_error(result["error"])
                    else:
                        rec = result["recommendation"]
                        info = result.get("player_info", {})
                        rname = (
                            info.name
                            if isinstance(info, PlayerInfo)
                            else info.get("name", resolved.name)
                        )
                        format_prediction(rname, rec, result=result)

                        save_choice = (
                            input("\nSave this player to your collection? (y/N): ").strip().lower()
                        )
                        if save_choice == "y":
                            pid = GuestAnalyzer.save_to_collection(result)
                            if pid:
                                print_info(f"Player saved to collection (ID: {pid}).")
                            else:
                                print_error("Failed to save player.")
                finally:
                    await analyzer.close()
                return

            if choice == "2" and db_player:
                MyPlayersRepo().add(db_player["id"])
                print_info(f"Tracked: {db_player['name']} (ID: {db_player['id']})")
                return

            if choice == "3" and db_player:
                api = SportScoreClient()
                try:
                    slug_val: str | None = db_player.get("slug")
                    if slug_val:
                        await sync_player(api, db_player["id"], slug_val, name=db_player["name"])
                    await fetch_sentiment(db_player["name"], db_player["id"])
                    result = orchestrator.predict_and_recommend(db_player["id"])
                    if result:
                        rec, scores, ef = result
                        format_prediction(
                            db_player["name"], rec, result={"scores": scores, "efootball_data": ef}
                        )
                    else:
                        print_info(f"Not enough data to predict for {db_player['name']}")
                finally:
                    await api.close()
                return

            if choice == "4" and db_player:
                result = orchestrator.predict_and_recommend(db_player["id"])
                if result:
                    rec, scores, ef = result
                    fmt_result: dict[str, object] = {"scores": scores, "efootball_data": ef}
                    format_prediction(db_player["name"], rec, result=fmt_result)
                else:
                    print_info(f"Not enough data to predict for {db_player['name']}")
                return

            print_error("Invalid choice. Please try again.")
    finally:
        await resolver.close()


def _check_db_player(name: str) -> Any | None:
    players = player_repo.find_by_name(name)
    if players:
        return players[0]
    return None


async def _add_player_by_name(name: str) -> int | None:
    api = SportScoreClient()
    try:
        result = await _select_player(api, name)
        if result is None:
            return None
        resolved_name, slug, position, team_name, _competition, nt_slug = result
        team_slug = team_name.lower().replace(" ", "-") if team_name else None

        info, _stats = await api.get_player(slug)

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
            slug=slug,
            position=position or info.position,
            team=team_slug,
            league=info.competition,
            nationality=info.nationality,
            national_team=nt_slug,
        )

        await sync_player(api, pid, slug, team_slug, nt_slug, name=resolved_name)
        await fetch_sentiment(resolved_name, pid)
        result = orchestrator.predict_and_recommend(pid)

        print_info(f"Added: {resolved_name} (ID: {pid}) — {position or info.position or '?'}")
        if nt_slug:
            print_info(f"  National Team: {info.nationality or nt_slug}")
        if result:
            rec, scores, ef = result
            format_prediction(resolved_name, rec, result={"scores": scores, "efootball_data": ef})

        return pid
    finally:
        await api.close()


async def _select_player(
    api: SportScoreClient,
    name: str,
) -> tuple[str, str, str | None, str | None, str | None, str | None] | None:
    from src.ui.selector import select_from_api

    results = await api.search_player(name)
    if not results:
        print_error(f"No players found matching '{name}'")
        return None

    selected = select_from_api(results)
    if selected is None:
        return None

    selected_nat = selected.nationality
    if not selected_nat:
        selected_nat = infer_nationality_from_team(selected.team)

    nt_slug = resolve_national_team_slug(selected_nat)
    if nt_slug and selected_nat:
        nt_label = selected_nat
    elif nt_slug:
        nt_label = nt_slug
    else:
        nt_label = None

    return (
        selected.name,
        selected.slug,
        selected.position,
        selected.team,
        selected.competition,
        nt_label,
    )
