"""Route conversation turns, validate requests, and format catalogue results."""

from p22.retrieval import ROLE_ALIASES, find_concepts, find_role, tokens

HELP = (
    "Ask for placement practice by role or skill. Roles: "
    + ", ".join(ROLE_ALIASES)
    + ". Use /context to view your role and last successful skill, "
    + "/reset to clear them, or /quit to exit."
)


class Assistant:
    def __init__(self, index, session):
        self.index = index
        self.session = session

    def respond(self, message):
        query = message.strip()
        if not query or len(query) > 500:
            return "Enter a question between 1 and 500 characters."
        command = query.casefold()
        if command == "/help":
            return HELP
        if command == "/reset":
            self.session.reset()
            return "Session context cleared."
        if command == "/context":
            role = self.session.role or "none"
            skill = self.session.skill_query or "none"
            return f"Role: {role}\nLast successful skill request: {skill}"
        if command.startswith("/"):
            return "Unknown command. Enter /help for available commands."

        role = find_role(query)
        if role:
            self.session.set_role(role)

        concepts = find_concepts(query)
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
            if not role_only:
                return "No catalogue skill recognized. Try SQL, charts, sorting, APIs, or another supported skill. Use /help for role names."

        resources = self.index.search(search_query, self.session.role)
        if not resources:
            return "No matching resources in the catalogue. Try a different skill or use /reset to clear the role filter."
        if concepts:
            self.session.remember_skill(query)
        scope = self.session.role or "all roles"
        lines = [f"Practice resources for {scope}:"]
        lines.extend(f"- [{item.id}] {item.title} — {item.summary}" for item in resources)
        return "\n".join(lines)
