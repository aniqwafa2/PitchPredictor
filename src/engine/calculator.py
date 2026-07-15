from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np

from src.config import config, lookup_league_strength, lookup_team_prestige
from src.database.repository import MatchAppearanceRepo, SeasonStatsRepo, SentimentRepo


@dataclass
class SeasonStatsData:
    competition: str = ""
    team: str = ""
    matches: int = 0
    goals: int = 0
    assists: int = 0
    minutes: int = 0
    rating: int | None = None
    shots: int = 0
    shots_on_target: int = 0
    passes: int = 0
    passes_accuracy: int = 0
    tackles: int = 0
    interceptions: int = 0
    dribbles: int = 0
    key_passes: int = 0


@dataclass
class MatchAppearanceData:
    match_date: str = ""
    competition: str = ""
    opponent: str = ""
    is_home: int = 0
    home_score: int | None = None
    away_score: int | None = None
    minutes_played: int = 0
    goals: int = 0
    assists: int = 0
    started: int = 0
    match_slug: str = ""


class CalculatorEngine:
    def __init__(self) -> None:
        self.w1 = config.WEIGHT_RECENT_FORM
        self.w2 = config.WEIGHT_PERFORMANCE
        self.w3 = config.WEIGHT_SENTIMENT
        self.w4 = config.WEIGHT_CONSISTENCY
        self.w5 = config.WEIGHT_REPUTATION

    def calculate(
        self,
        player_id: int,
        team_name: str | None = None,
        league_name: str | None = None,
        age: int | None = None,
        baseline_rating: float | None = None,
    ) -> dict[str, Any] | None:
        stats_raw = SeasonStatsRepo().get_latest(player_id)
        matches_raw = MatchAppearanceRepo().recent(player_id, limit=10)
        polarity = SentimentRepo().average_polarity(player_id)

        season_stats: SeasonStatsData | None = None
        if stats_raw:
            season_stats = SeasonStatsData(
                competition=stats_raw.get("competition", ""),
                team=stats_raw.get("team", ""),
                matches=stats_raw.get("matches", 0),
                goals=stats_raw.get("goals", 0),
                assists=stats_raw.get("assists", 0),
                minutes=stats_raw.get("minutes", 0),
                rating=stats_raw.get("rating", 0),
                shots=stats_raw.get("shots", 0),
                shots_on_target=stats_raw.get("shots_on_target", 0),
                passes=stats_raw.get("passes", 0),
                passes_accuracy=stats_raw.get("passes_accuracy", 0),
                tackles=stats_raw.get("tackles", 0),
                interceptions=stats_raw.get("interceptions", 0),
                dribbles=stats_raw.get("dribbles", 0),
                key_passes=stats_raw.get("key_passes", 0),
            )
            if team_name is None:
                team_name = stats_raw.get("team") or team_name
            if league_name is None:
                league_name = stats_raw.get("competition") or league_name

        matches = [
            MatchAppearanceData(
                match_date=m.get("match_date", ""),
                competition=m.get("competition", ""),
                opponent=m.get("opponent", ""),
                is_home=int(m.get("is_home", 0)),
                home_score=m.get("home_score"),
                away_score=m.get("away_score"),
                minutes_played=m.get("minutes_played", 0),
                goals=m.get("goals", 0),
                assists=m.get("assists", 0),
                started=int(m.get("started", 0)),
                match_slug=m.get("match_slug", ""),
            )
            for m in matches_raw
        ]

        return self._combine(
            season_stats, matches, polarity, team_name, league_name, age, baseline_rating
        )

    def calculate_from_data(
        self,
        season_stats: SeasonStatsData | None,
        match_appearances: list[MatchAppearanceData],
        sentiment_polarity: float = 0.0,
        team_name: str | None = None,
        league_name: str | None = None,
        age: int | None = None,
        baseline_rating: float | None = None,
    ) -> dict[str, Any] | None:
        if team_name is None and season_stats is not None:
            team_name = season_stats.team or None
        if league_name is None and season_stats is not None:
            league_name = season_stats.competition or None
        return self._combine(
            season_stats,
            match_appearances,
            sentiment_polarity,
            team_name,
            league_name,
            age,
            baseline_rating,
        )

    def _combine(
        self,
        season_stats: SeasonStatsData | None,
        matches: list[MatchAppearanceData],
        polarity: float,
        team_name: str | None = None,
        league_name: str | None = None,
        age: int | None = None,
        baseline_rating: float | None = None,
    ) -> dict[str, Any] | None:
        form_score = self._compute_form_score(matches, season_stats)
        perf_score = self._compute_performance_score(season_stats)
        sent_score = self._compute_sentiment_score(polarity)
        cons_score = self._compute_consistency_score(matches, season_stats)
        rep_score = self._compute_reputation_score(team_name, league_name, age, baseline_rating)

        if form_score is None:
            return None

        total_weight = self.w1 + self.w2 + self.w3 + self.w4 + self.w5
        if total_weight > 0:
            n1 = self.w1 / total_weight
            n2 = self.w2 / total_weight
            n3 = self.w3 / total_weight
            n4 = self.w4 / total_weight
            n5 = self.w5 / total_weight
        else:
            n1 = n2 = n3 = n4 = n5 = 0.2

        raw = n1 * form_score + n2 * perf_score + n3 * sent_score + n4 * cons_score + n5 * rep_score

        potential_score = min(100.0, max(0.0, raw * 100.0))
        upgrade_prob = self._sigmoid(raw - 0.5) * 0.8 + 0.1

        return {
            "potential_score": round(potential_score, 1),
            "upgrade_probability": round(upgrade_prob, 3),
            "form_score": round(form_score, 3),
            "performance_score": round(perf_score, 3),
            "sentiment_score": round(sent_score, 3),
            "consistency_score": round(cons_score, 3),
            "reputation_score": round(rep_score, 3),
        }

    @staticmethod
    def _compute_form_score(
        matches: list[MatchAppearanceData],
        season_stats: SeasonStatsData | None,
    ) -> float | None:
        if not matches:
            if (
                season_stats
                and season_stats.matches > 0
                and season_stats.rating is not None
                and season_stats.rating > 0
            ):
                return min(1.0, season_stats.rating / 10.0)
            return 0.5

        weights = np.exp(-np.arange(len(matches)) * 0.3)
        weighted_sum = 0.0
        total_weight = 0.0
        today = datetime.now().date()

        for i, m in enumerate(matches):
            days_ago = (today - datetime.strptime(m.match_date, "%Y-%m-%d").date()).days
            freshness = np.exp(-days_ago * 0.03)
            has_goals = min(1.2, m.goals * 0.25)
            started = 0.7 if m.started else 0.3
            w = weights[i] * freshness
            score = started + has_goals
            weighted_sum += w * score
            total_weight += w

        return float(min(1.0, weighted_sum / total_weight)) if total_weight > 0 else 0.5

    @staticmethod
    def _compute_performance_score(season_stats: SeasonStatsData | None) -> float:
        if not season_stats or season_stats.matches == 0:
            return 0.5

        matches = season_stats.matches
        goals_per_game = season_stats.goals / max(1, matches)
        assists_per_game = season_stats.assists / max(1, matches)
        min_per_game = season_stats.minutes / max(1, matches)

        goal_score = min(1.0, goals_per_game * 2.0)
        assist_score = min(1.0, assists_per_game * 3.0)
        minutes_score = min(1.0, min_per_game / 90.0)

        raw = 0.4 * goal_score + 0.25 * assist_score + 0.35 * minutes_score
        return float(min(1.0, raw))

    @staticmethod
    def _compute_sentiment_score(polarity: float) -> float:
        return (polarity + 1.0) / 2.0

    @staticmethod
    def _compute_consistency_score(
        matches: list[MatchAppearanceData],
        season_stats: SeasonStatsData | None,
    ) -> float:
        if len(matches) < 3:
            if season_stats and season_stats.matches > 0:
                return 0.5
            return 0.5

        appearances = [1 if m.started else 0.5 for m in matches]
        std = np.std(appearances) if len(appearances) > 1 else 0.0
        return float(1.0 - min(1.0, std))

    @staticmethod
    def _compute_reputation_score(
        team_name: str | None,
        league_name: str | None,
        age: int | None,
        baseline_rating: float | None = None,
    ) -> float:
        if baseline_rating is not None:
            return max(0.0, min(1.0, baseline_rating / 100.0))
        team_score = lookup_team_prestige(team_name)
        league_score = lookup_league_strength(league_name)
        age_score = CalculatorEngine._age_factor(age)
        return 0.5 * team_score + 0.3 * league_score + 0.2 * age_score

    @staticmethod
    def _age_factor(age: int | None) -> float:
        if age is None:
            return 0.80
        peak = 25
        variance = 0.004
        return float(max(0.3, 1.0 - variance * (age - peak) ** 2))

    @staticmethod
    def _sigmoid(x: float) -> float:
        return float(1.0 / (1.0 + np.exp(-4.0 * x)))
