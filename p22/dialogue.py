"""Route conversation turns, persist goals, analyze skill gaps, and format results."""

from __future__ import annotations

import re

from p22.retrieval import ROLE_ALIASES, find_concepts, find_role, tokens
from p22.skill_gap import analyze_skill_gaps, format_skill_gap_report

HELP = (
    "Ask for placement practice by role or skill. Roles: "
    + ", ".join(ROLE_ALIASES)
    + ". Commands: /goal [text], /skills <list>, /weak <list>, /done <id>, "
    + "/gap, /stats, /context, /reset, /quit."
)

RESOURCE_ID_PATTERN = re.compile(r"\bR\d{2,3}\b", re.IGNORECASE)
GAP_PHRASES = (
    "skill gap",
    "skill gaps",
    "analyze my gaps",
    "what should i practice",
    "recommend practice",
    "practice plan",
    "readiness",
)


class Assistant:
    def __init__(self, index, session):
        self.index = index
        self.session = session

    def _format_context(self) -> str:
        role = self.session.role or "none"
        skill = self.session.skill_query or "none"
        goal_notes = self.session.goal_notes or "none"
        known = ", ".join(sorted(self.session.known_skills)) or "none"
        weak = ", ".join(sorted(self.session.weak_skills)) or "none"
        done = ", ".join(sorted(self.session.completed_resources)) or "none"
        return (
            f"Role: {role}\n"
            f"Goal notes: {goal_notes}\n"
            f"Known skills: {known}\n"
            f"Weak skills: {weak}\n"
            f"Completed resources: {done}\n"
            f"Last successful skill request: {skill}"
        )

    def _run_gap_analysis(self) -> str:
        report = analyze_skill_gaps(self.index, self.session)
        if report is None:
            return (
                "Set a target role first (e.g., data analyst, backend developer, "
                "or software engineer) using /goal <role> or mention a role before running /gap."
            )
        return format_skill_gap_report(report)

    def _handle_command(self, query: str) -> str:
        parts = query.split(maxsplit=1)
        cmd = parts[0].casefold()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "/help":
            return HELP
        if cmd == "/reset":
            self.session.reset()
            return "Session context cleared."
        if cmd == "/context":
            return self._format_context()
        if cmd == "/stats":
            stats = self.index.stats()
            return (
                f"Indexed {stats['total_permitted']} permitted resources "
                f"({stats['aptitude']} aptitude, {stats['interview']} interview; "
                f"{stats['skipped_unpermitted']} unpermitted skipped) across "
                f"{stats['faiss_vectors']} FAISS vectors."
            )
        if cmd == "/gap":
            return self._run_gap_analysis()
        if cmd == "/goal":
            if not arg:
                role = self.session.role or "none"
                notes = self.session.goal_notes or "none"
                return f"Current goal role: {role}\nGoal notes: {notes}"
            role = find_role(arg)
            if role:
                self.session.set_role(role)
            self.session.set_goal_notes(arg)
            weak = find_concepts(arg) if ("weak" in arg.casefold() or "improve" in arg.casefold()) else frozenset()
            if weak:
                self.session.add_weak_skills(weak)
            return f"Goal saved. Target role: {self.session.role or 'unspecified'}."
        if cmd in {"/skills", "/known"}:
            concepts = find_concepts(arg)
            if not concepts:
                return "Specify at least one supported skill (e.g., /skills sql, sorting, quantitative)."
            self.session.add_known_skills(concepts)
            return f"Recorded known skills: {', '.join(sorted(concepts))}."
        if cmd == "/weak":
            concepts = find_concepts(arg)
            if not concepts:
                return "Specify at least one supported weak skill (e.g., /weak statistics, apis)."
            self.session.add_weak_skills(concepts)
            return f"Recorded weak areas: {', '.join(sorted(concepts))}."
        if cmd == "/done":
            ids = [match.upper() for match in RESOURCE_ID_PATTERN.findall(arg)]
            if not ids:
                return "Provide one or more resource IDs (e.g., /done R01)."
            marked = []
            missing = []
            for res_id in ids:
                res = self.index.get_by_id(res_id)
                if res is None:
                    missing.append(res_id)
                else:
                    self.session.mark_completed(res.id, res.concepts)
                    marked.append(res.id)
            parts_out = []
            if marked:
                parts_out.append(f"Marked completed: {', '.join(marked)}.")
            if missing:
                parts_out.append(f"Unknown resource IDs: {', '.join(missing)}.")
            return " ".join(parts_out)

        return "Unknown command. Enter /help for available commands."

    def respond(self, message: str) -> str:
        query = message.strip()
        if not query or len(query) > 500:
            return "Enter a question between 1 and 500 characters."
        if query.startswith("/"):
            return self._handle_command(query)

        lowered = query.casefold()
        role = find_role(query)
        if role:
            self.session.set_role(role)

        # Natural-language completion update (e.g. "I completed R01").
        if any(word in lowered for word in ("completed ", "finished ", "done with ")):
            ids = [match.upper() for match in RESOURCE_ID_PATTERN.findall(query)]
            if ids:
                marked = []
                for res_id in ids:
                    res = self.index.get_by_id(res_id)
                    if res is not None:
                        self.session.mark_completed(res.id, res.concepts)
                        marked.append(res.id)
                if marked:
                    return f"Marked completed: {', '.join(marked)}. Use /gap for updated recommendations."

        # Natural-language known/weak skill updates.
        concepts = find_concepts(query)
        if any(phrase in lowered for phrase in ("i know ", "already know ", "strong in ")):
            if concepts:
                self.session.add_known_skills(concepts)
                if not any(phrase in lowered for phrase in GAP_PHRASES):
                    return (
                        f"Recorded known skills: {', '.join(sorted(concepts))}. "
                        "Use /gap to analyze skill gaps and get practice recommendations."
                    )

        if any(phrase in lowered for phrase in ("weak in ", "struggling with ", "need to improve ")):
            if concepts:
                self.session.add_weak_skills(concepts)
                if not any(phrase in lowered for phrase in GAP_PHRASES) and "practice" not in lowered:
                    return (
                        f"Recorded weak areas: {', '.join(sorted(concepts))}. "
                        "Use /gap to get targeted practice recommendations."
                    )

        # Natural-language goal setting (without an immediate search request).
        if any(phrase in lowered for phrase in ("my goal is", "aiming for", "preparing for")) and not concepts:
            self.session.set_goal_notes(query)
            if not any(phrase in lowered for phrase in GAP_PHRASES):
                return (
                    f"Saved your goal for {self.session.role or 'placement preparation'}. "
                    "Ask for a skill or run /gap for personalized recommendations."
                )

        # Natural-language skill-gap analysis request.
        if any(phrase in lowered for phrase in GAP_PHRASES):
            return self._run_gap_analysis()

        search_query = query
        general_request = tokens(query) in {"more practice", "show resources", "show practice"}
        if general_request and self.session.skill_query:
            search_query = self.session.skill_query
        elif not concepts and not general_request:
            # Browse by role only when the query has no extra topic words.
            role_only = role and any(
                tokens(query) in {alias, f"resources for {alias}", f"practice for {alias}"}
                for alias in ROLE_ALIASES[role]
            )
            if not role_only and not self.index.has_semantic_match(query):
                return (
                    "No catalogue skill recognized. Try SQL, charts, sorting, APIs, "
                    "quantitative aptitude, logical reasoning, or another supported skill. "
                    "Use /help for role names."
                )

        resources = self.index.search(search_query, self.session.role)
        if not resources:
            return "No matching resources in the catalogue. Try a different skill or use /reset to clear the role filter."

        if concepts:
            self.session.remember_skill(query)
        self.session.log_turn(query, self.session.role, concepts, [item.id for item in resources])

        scope = self.session.role or "all roles"
        lines = [f"Practice resources for {scope}:"]
        lines.extend(
            f"- [{item.id}] {item.title} — {item.summary} ({item.category}, {item.difficulty})"
            for item in resources
        )
        return "\n".join(lines)
