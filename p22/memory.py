"""Keep the user's role and last successful skill request within one session."""

from dataclasses import dataclass


@dataclass
class Session:
    role: str | None = None
    skill_query: str | None = None

    def set_role(self, role):
        if role != self.role:
            self.skill_query = None
        self.role = role

    def remember_skill(self, query):
        self.skill_query = query

    def reset(self):
        self.role = None
        self.skill_query = None
