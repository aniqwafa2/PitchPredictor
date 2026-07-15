from typing import Any

from src.database.connection import get_connection


class PlayerRepo:
    def upsert(
        self,
        name: str,
        slug: str | None = None,
        position: str | None = None,
        team: str | None = None,
        league: str | None = None,
        nationality: str | None = None,
        national_team: str | None = None,
    ) -> int:
        conn = get_connection()
        cur = conn.execute(
            """INSERT INTO players (name, slug, position, team, league, nationality, national_team)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(slug) DO UPDATE SET
                 name=excluded.name, position=excluded.position,
                 team=excluded.team, league=excluded.league,
                 nationality=excluded.nationality,
                 national_team=excluded.national_team""",
            (name, slug, position, team, league, nationality, national_team),
        )
        conn.commit()

        rowid = cur.lastrowid
        if rowid is not None:
            return rowid
        if slug is not None:
            found = self.find_by_slug(slug)
            if found is not None:
                return found["id"]
        return 0

    def find_by_slug(self, slug: str) -> dict[str, Any] | None:
        cur = get_connection().execute("SELECT * FROM players WHERE slug = ?", (slug,))
        row = cur.fetchone()
        return dict(row) if row else None

    def find_by_id(self, pid: int) -> dict[str, Any] | None:
        cur = get_connection().execute("SELECT * FROM players WHERE id = ?", (pid,))
        row = cur.fetchone()
        return dict(row) if row else None

    def find_by_name(self, name: str) -> list[dict[str, Any]]:
        cur = get_connection().execute("SELECT * FROM players WHERE name LIKE ?", (f"%{name}%",))
        return [dict(r) for r in cur.fetchall()]

    def update_national_team(self, pid: int, national_team: str | None) -> None:
        conn = get_connection()
        conn.execute("UPDATE players SET national_team = ? WHERE id = ?", (national_team, pid))
        conn.commit()

    def update_nationality_and_team(
        self, pid: int, nationality: str | None, national_team: str | None
    ) -> None:
        conn = get_connection()
        conn.execute(
            "UPDATE players SET nationality = ?, national_team = ? WHERE id = ?",
            (nationality, national_team, pid),
        )
        conn.commit()

    def update_team_and_league(self, pid: int, team: str | None, league: str | None) -> None:
        conn = get_connection()
        conn.execute("UPDATE players SET team = ?, league = ? WHERE id = ?", (team, league, pid))
        conn.commit()

    def list_all(self) -> list[dict[str, Any]]:
        cur = get_connection().execute("SELECT * FROM players ORDER BY name")
        return [dict(r) for r in cur.fetchall()]

    def save_efootball_data(self, pid: int, ovr: int, base_ovr: int) -> None:
        conn = get_connection()
        conn.execute(
            "UPDATE players SET efootball_ovr = ?, efootball_base_ovr = ? WHERE id = ?",
            (ovr, base_ovr, pid),
        )
        conn.commit()

    def get_efootball_data(self, pid: int) -> dict[str, Any] | None:
        cur = get_connection().execute(
            "SELECT efootball_ovr, efootball_base_ovr FROM players WHERE id = ?", (pid,)
        )
        row = cur.fetchone()
        if row is None:
            return None
        ovr = row["efootball_ovr"]
        base_ovr = row["efootball_base_ovr"]
        if ovr is None:
            return None
        return {"ovr": ovr, "base_ovr": base_ovr}

    def delete(self, pid: int) -> bool:
        conn = get_connection()
        cur = conn.execute("DELETE FROM players WHERE id = ?", (pid,))
        conn.commit()
        return cur.rowcount > 0

    def delete_with_dependencies(self, pid: int) -> bool:
        conn = get_connection()
        conn.execute("DELETE FROM sentiment WHERE player_id = ?", (pid,))
        conn.execute("DELETE FROM predictions WHERE player_id = ?", (pid,))
        conn.execute("DELETE FROM match_appearances WHERE player_id = ?", (pid,))
        conn.execute("DELETE FROM player_season_stats WHERE player_id = ?", (pid,))
        conn.execute("DELETE FROM my_players WHERE player_id = ?", (pid,))
        cur = conn.execute("DELETE FROM players WHERE id = ?", (pid,))
        conn.commit()
        return cur.rowcount > 0

    def search_fuzzy(self, name: str, threshold: float = 0.4) -> list[dict[str, Any]]:
        from rapidfuzz import fuzz

        conn = get_connection()
        cur = conn.execute("SELECT * FROM players")
        results: list[dict[str, Any]] = []
        query_lower = name.lower().strip()
        for row in cur.fetchall():
            p = dict(row)
            ratio = fuzz.partial_ratio(query_lower, (p["name"] or "").lower()) / 100.0
            if ratio >= threshold:
                p["confidence"] = round(ratio, 3)
                results.append(p)
        results.sort(key=lambda x: x.get("confidence", 0.0), reverse=True)
        return results


class SeasonStatsRepo:
    def upsert(self, player_id: int, **kw: Any) -> int:
        conn = get_connection()
        competition = kw.get("competition", "")
        fields = {k: v for k, v in kw.items() if k != "competition"}
        cols = ", ".join(fields.keys())
        vals = ", ".join("?" for _ in fields)
        cur = conn.execute(
            f"""INSERT INTO player_season_stats (player_id, competition, {cols})
                VALUES (?, ?, {vals})
                ON CONFLICT DO NOTHING""",
            (player_id, competition, *fields.values()),
        )
        conn.commit()
        return cur.lastrowid or 0

    def get_latest(self, player_id: int) -> dict[str, Any] | None:
        sql = (
            "SELECT * FROM player_season_stats WHERE player_id = ? ORDER BY fetched_at DESC LIMIT 1"
        )
        cur = get_connection().execute(sql, (player_id,))
        row = cur.fetchone()
        return dict(row) if row else None


class MatchAppearanceRepo:
    def bulk_upsert(self, player_id: int, matches: list[dict[str, Any]]) -> None:
        conn = get_connection()
        for m in matches:
            conn.execute(
                """INSERT INTO match_appearances
                   (player_id, match_date, competition, opponent, is_home,
                    home_score, away_score, minutes_played, goals, assists,
                    started, match_slug)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT DO NOTHING""",
                (
                    player_id,
                    m.get("match_date"),
                    m.get("competition"),
                    m.get("opponent"),
                    int(m.get("is_home", False)),
                    m.get("home_score"),
                    m.get("away_score"),
                    m.get("minutes_played", 0),
                    m.get("goals", 0),
                    m.get("assists", 0),
                    int(m.get("started", False)),
                    m.get("match_slug"),
                ),
            )
        conn.commit()

    def recent(self, player_id: int, limit: int = 10) -> list[dict[str, Any]]:
        cur = get_connection().execute(
            "SELECT * FROM match_appearances WHERE player_id = ? ORDER BY match_date DESC LIMIT ?",
            (player_id, limit),
        )
        return [dict(r) for r in cur.fetchall()]


class MyPlayersRepo:
    def add(self, player_id: int) -> int:
        conn = get_connection()
        cur = conn.execute(
            "INSERT OR IGNORE INTO my_players (player_id) VALUES (?)",
            (player_id,),
        )
        conn.commit()
        rowid = cur.lastrowid
        if rowid is not None and rowid > 0:
            return rowid
        row = conn.execute("SELECT id FROM my_players WHERE player_id = ?", (player_id,)).fetchone()
        return row["id"] if row else 0

    def list_all(self) -> list[dict[str, Any]]:
        cur = get_connection().execute(
            """SELECT mp.id, pl.id AS player_id, pl.name, pl.slug, pl.team, pl.position
               FROM my_players mp
               JOIN players pl ON pl.id = mp.player_id
               ORDER BY mp.added_at DESC"""
        )
        return [dict(r) for r in cur.fetchall()]

    def list_with_predictions(self) -> list[dict[str, Any]]:
        conn = get_connection()
        cur = conn.execute(
            """SELECT mp.id, pl.id AS player_id, pl.name, pl.slug, pl.team, pl.position,
                      pr.potential_score, pr.upgrade_probability, pr.recommendation,
                      pr.calculated_at
               FROM my_players mp
               JOIN players pl ON pl.id = mp.player_id
               LEFT JOIN (
                 SELECT player_id, potential_score, upgrade_probability,
                        recommendation, calculated_at
                 FROM predictions
                 WHERE id IN (SELECT MAX(id) FROM predictions GROUP BY player_id)
               ) pr ON pr.player_id = mp.player_id
               ORDER BY mp.added_at DESC"""
        )
        return [dict(r) for r in cur.fetchall()]

    def remove(self, player_id: int) -> bool:
        conn = get_connection()
        cur = conn.execute("DELETE FROM my_players WHERE player_id = ?", (player_id,))
        conn.commit()
        return cur.rowcount > 0


class PredictionRepo:
    def save(
        self,
        player_id: int,
        potential_score: float,
        upgrade_probability: float,
        recommendation: str,
        form_score: float = 0.0,
        performance_score: float = 0.0,
        sentiment_score: float = 0.0,
        consistency_score: float = 0.0,
        reputation_score: float = 0.0,
    ) -> int:
        conn = get_connection()
        cur = conn.execute(
            """INSERT INTO predictions
               (player_id, potential_score, upgrade_probability, recommendation,
                form_score, performance_score, sentiment_score, consistency_score,
                reputation_score)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                player_id,
                potential_score,
                upgrade_probability,
                recommendation,
                form_score,
                performance_score,
                sentiment_score,
                consistency_score,
                reputation_score,
            ),
        )
        conn.commit()
        rowid = cur.lastrowid
        return rowid if rowid is not None else 0

    def latest_for_player(self, player_id: int) -> dict[str, Any] | None:
        cur = get_connection().execute(
            "SELECT * FROM predictions WHERE player_id = ? ORDER BY calculated_at DESC LIMIT 1",
            (player_id,),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    def get_recent(self, player_id: int, limit: int = 5) -> list[dict[str, Any]]:
        cur = get_connection().execute(
            "SELECT * FROM predictions WHERE player_id = ? ORDER BY calculated_at DESC LIMIT ?",
            (player_id, limit),
        )
        return [dict(r) for r in cur.fetchall()]


class SentimentRepo:
    def save(self, player_id: int, source: str, headline: str, polarity: float) -> None:
        conn = get_connection()
        conn.execute(
            "INSERT INTO sentiment (player_id, source, headline, polarity) VALUES (?, ?, ?, ?)",
            (player_id, source, headline, polarity),
        )
        conn.commit()

    def average_polarity(self, player_id: int, limit: int = 10) -> float:
        sql = (
            "SELECT AVG(polarity) FROM"
            " (SELECT polarity FROM sentiment"
            " WHERE player_id = ? ORDER BY fetched_at DESC LIMIT ?)"
        )
        cur = get_connection().execute(sql, (player_id, limit))
        row = cur.fetchone()
        return row[0] if row and row[0] is not None else 0.0
