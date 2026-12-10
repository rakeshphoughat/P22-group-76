"""Persist the student's target role, goals, skills, and follow-up state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from p22.storage import PlacementDatabase


@dataclass
class Session:
    """In-memory and SQLite-backed student goal and follow-up state."""

    db: PlacementDatabase | None = None
    profile_id: str = "default"
    role: str | None = None
    skill_query: str | None = None
    goal_notes: str | None = None
    known_skills: set[str] = field(default_factory=set)
    weak_skills: set[str] = field(default_factory=set)
    completed_resources: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self.db is not None:
            saved = self.db.load_profile(self.profile_id)
            if self.role is None:
                self.role = saved["role"]
            if self.skill_query is None:
                self.skill_query = saved["skill_query"]
            if self.goal_notes is None:
                self.goal_notes = saved["goal_notes"]
            if not self.known_skills:
                self.known_skills = set(saved["known_skills"])
            if not self.weak_skills:
                self.weak_skills = set(saved["weak_skills"])
            if not self.completed_resources:
                self.completed_resources = set(saved["completed_resources"])

    def _persist(self) -> None:
        if self.db is not None:
            self.db.save_profile(
                self.profile_id,
                role=self.role,
                skill_query=self.skill_query,
                goal_notes=self.goal_notes,
                known_skills=self.known_skills,
                weak_skills=self.weak_skills,
                completed_resources=self.completed_resources,
            )

    def set_role(self, role: str) -> None:
        if role != self.role:
            self.skill_query = None
        self.role = role
        self._persist()

    def remember_skill(self, query: str) -> None:
        self.skill_query = query
        self._persist()

    def set_goal_notes(self, notes: str) -> None:
        self.goal_notes = notes.strip() or None
        self._persist()

    def add_known_skills(self, skills: Iterable[str]) -> None:
        added = set(skills)
        self.known_skills |= added
        self.weak_skills -= added
        self._persist()

    def add_weak_skills(self, skills: Iterable[str]) -> None:
        added = set(skills)
        self.weak_skills |= added
        self.known_skills -= added
        self._persist()

    def mark_completed(self, resource_id: str, covered_concepts: Iterable[str] = ()) -> None:
        self.completed_resources.add(resource_id)
        for concept in covered_concepts:
            self.weak_skills.discard(concept)
            self.known_skills.add(concept)
        self._persist()

    def log_turn(
        self,
        query: str,
        detected_role: str | None,
        detected_concepts: Iterable[str],
        returned_ids: Iterable[str],
    ) -> None:
        if self.db is not None:
            self.db.record_interaction(
                self.profile_id,
                query,
                detected_role,
                detected_concepts,
                returned_ids,
            )

    def recent_history(self, limit: int = 5) -> list[dict]:
        if self.db is None:
            return []
        return self.db.get_recent_interactions(self.profile_id, limit=limit)

    def reset(self) -> None:
        self.role = None
        self.skill_query = None
        self.goal_notes = None
        self.known_skills.clear()
        self.weak_skills.clear()
        self.completed_resources.clear()
        if self.db is not None:
            self.db.clear_profile(self.profile_id)
