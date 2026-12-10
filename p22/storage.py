"""SQLite persistence for permitted placement resources and student goal state."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PlacementDatabase:
    """Manage SQLite storage for indexed resources, student goals, and history."""

    def __init__(self, db_path: str | Path = ":memory:"):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self.conn:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS resources (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    roles_json TEXT NOT NULL,
                    concepts_json TEXT NOT NULL,
                    category TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    source TEXT NOT NULL,
                    permitted INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS student_profiles (
                    profile_id TEXT PRIMARY KEY,
                    role TEXT,
                    skill_query TEXT,
                    goal_notes TEXT,
                    known_skills_json TEXT NOT NULL DEFAULT '[]',
                    weak_skills_json TEXT NOT NULL DEFAULT '[]',
                    completed_resources_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interaction_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    query TEXT NOT NULL,
                    detected_role TEXT,
                    detected_concepts_json TEXT NOT NULL DEFAULT '[]',
                    returned_ids_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );
                """
            )

    def sync_resources(self, resources: Iterable[object]) -> int:
        """Replace indexed resources in SQLite with the current permitted catalogue."""
        now = _utc_now()
        rows = [
            (
                item.id,
                item.title,
                item.summary,
                json.dumps(sorted(item.roles)),
                json.dumps(sorted(item.concepts)),
                item.category,
                item.difficulty,
                item.source,
                1 if item.permitted else 0,
                now,
            )
            for item in resources
        ]
        with self.conn:
            self.conn.execute("DELETE FROM resources")
            self.conn.executemany(
                """
                INSERT INTO resources (
                    id, title, summary, roles_json, concepts_json,
                    category, difficulty, source, permitted, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def load_permitted_resources(self) -> list[dict]:
        """Return all permitted resource records stored in SQLite."""
        cursor = self.conn.execute(
            """
            SELECT id, title, summary, roles_json, concepts_json,
                   category, difficulty, source, permitted
            FROM resources
            WHERE permitted = 1
            ORDER BY id ASC
            """
        )
        results = []
        for row in cursor.fetchall():
            results.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "summary": row["summary"],
                    "roles": tuple(json.loads(row["roles_json"])),
                    "concepts": frozenset(json.loads(row["concepts_json"])),
                    "category": row["category"],
                    "difficulty": row["difficulty"],
                    "source": row["source"],
                    "permitted": bool(row["permitted"]),
                }
            )
        return results

    def load_profile(self, profile_id: str = "default") -> dict:
        """Load persisted student goals and skills for profile_id."""
        row = self.conn.execute(
            """
            SELECT role, skill_query, goal_notes, known_skills_json,
                   weak_skills_json, completed_resources_json
            FROM student_profiles
            WHERE profile_id = ?
            """,
            (profile_id,),
        ).fetchone()
        if row is None:
            return {
                "role": None,
                "skill_query": None,
                "goal_notes": None,
                "known_skills": set(),
                "weak_skills": set(),
                "completed_resources": set(),
            }
        return {
            "role": row["role"],
            "skill_query": row["skill_query"],
            "goal_notes": row["goal_notes"],
            "known_skills": set(json.loads(row["known_skills_json"])),
            "weak_skills": set(json.loads(row["weak_skills_json"])),
            "completed_resources": set(json.loads(row["completed_resources_json"])),
        }

    def save_profile(
        self,
        profile_id: str,
        *,
        role: str | None,
        skill_query: str | None,
        goal_notes: str | None,
        known_skills: Iterable[str],
        weak_skills: Iterable[str],
        completed_resources: Iterable[str],
    ) -> None:
        """Persist the student's target role, goals, skills, and progress."""
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO student_profiles (
                    profile_id, role, skill_query, goal_notes,
                    known_skills_json, weak_skills_json, completed_resources_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    role = excluded.role,
                    skill_query = excluded.skill_query,
                    goal_notes = excluded.goal_notes,
                    known_skills_json = excluded.known_skills_json,
                    weak_skills_json = excluded.weak_skills_json,
                    completed_resources_json = excluded.completed_resources_json,
                    updated_at = excluded.updated_at
                """,
                (
                    profile_id,
                    role,
                    skill_query,
                    goal_notes,
                    json.dumps(sorted(set(known_skills))),
                    json.dumps(sorted(set(weak_skills))),
                    json.dumps(sorted(set(completed_resources))),
                    _utc_now(),
                ),
            )

    def clear_profile(self, profile_id: str = "default") -> None:
        """Remove persisted state and interaction logs for profile_id."""
        with self.conn:
            self.conn.execute(
                "DELETE FROM student_profiles WHERE profile_id = ?",
                (profile_id,),
            )
            self.conn.execute(
                "DELETE FROM interaction_history WHERE profile_id = ?",
                (profile_id,),
            )

    def record_interaction(
        self,
        profile_id: str,
        query: str,
        detected_role: str | None,
        detected_concepts: Iterable[str],
        returned_ids: Iterable[str],
    ) -> None:
        """Log a search turn for follow-up context and auditability."""
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO interaction_history (
                    profile_id, query, detected_role, detected_concepts_json,
                    returned_ids_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    query,
                    detected_role,
                    json.dumps(sorted(set(detected_concepts))),
                    json.dumps(list(returned_ids)),
                    _utc_now(),
                ),
            )

    def get_recent_interactions(self, profile_id: str = "default", limit: int = 5) -> list[dict]:
        """Return the most recent logged interactions for profile_id."""
        rows = self.conn.execute(
            """
            SELECT query, detected_role, detected_concepts_json, returned_ids_json, created_at
            FROM interaction_history
            WHERE profile_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (profile_id, limit),
        ).fetchall()
        return [
            {
                "query": row["query"],
                "detected_role": row["detected_role"],
                "detected_concepts": json.loads(row["detected_concepts_json"]),
                "returned_ids": json.loads(row["returned_ids_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def close(self) -> None:
        self.conn.close()
