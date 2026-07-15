from src.config import lookup_league_strength, lookup_team_prestige
from src.database.repository import MatchAppearanceRepo, PlayerRepo, SeasonStatsRepo


class FeatureEngine:
    def __init__(self) -> None:
        self.stats_repo = SeasonStatsRepo()
        self.match_repo = MatchAppearanceRepo()
        self.player_repo = PlayerRepo()

    def extract(self, player_id: int) -> list[float]:
        season = self.stats_repo.get_latest(player_id)
        matches = self.match_repo.recent(player_id, limit=10)
        player = self.player_repo.find_by_id(player_id)

        features = []

        if season and season["matches"] > 0:
            features.append(season["goals"] / max(1, season["matches"]))
            features.append(season["assists"] / max(1, season["matches"]))
            features.append(season["minutes"] / max(1, season["matches"]) / 90.0)
            features.append(season["rating"] / max(1, season["matches"]) / 1000.0)
            features.append(season["shots"] / max(1, season["matches"]))
            features.append(season["tackles"] / max(1, season["matches"]))
            features.append(season["passes"] / max(1, season["matches"]) / 50.0)
        else:
            features.extend([0.0] * 7)

        recent_goals = sum(m["goals"] for m in matches[:5])
        recent_started = sum(1 for m in matches[:5] if m["started"])
        features.append(recent_goals)
        features.append(recent_started / max(1, min(5, len(matches))))

        features.append(len(matches) / 10.0)

        if player:
            team_score = lookup_team_prestige(player.get("team"))
            league_score = lookup_league_strength(player.get("league"))
            rep = 0.5 * team_score + 0.3 * league_score + 0.2 * 0.8
            features.append(rep)
        else:
            features.append(0.5)

        return features
