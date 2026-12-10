"""Offline semantic search over a small, curated placement vocabulary."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

CONCEPTS = {
    "sql": ("sql", "database", "databases", "queries", "relational", "joins"),
    "visualization": ("visualization", "chart", "charts", "graphs", "dashboard", "dashboards",
                      "plot trends", "visual representation", "visualize data", "visualise data"),
    "statistics": ("statistics", "probability", "hypothesis testing", "sampling",
                   "statistical analysis", "analyse a sample", "analyze a sample",
                   "analyse a random sample", "analyze a random sample"),
    "sorting": ("sorting", "sort", "order items", "putting things in order",
                "ascending order", "descending order", "arrange numbers", "arrange items"),
    "searching": ("searching", "binary search", "finding items quickly", "find items quickly",
                  "locate an element", "locate items", "find an element efficiently"),
    "api": ("api", "apis", "http", "web services", "rest"),
    "behavioral": ("behavioral", "behavioural", "teamwork", "star method"),
    "spreadsheets": ("spreadsheets", "spreadsheet", "excel", "pivot tables"),
}
ROLE_ALIASES = {
    "data analyst": ("data analyst", "data analysis", "analytics"),
    "backend developer": ("backend developer", "back end developer", "backend"),
    "software engineer": ("software engineer", "software engineering", "sde"),
}
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

def tokens(text):
    return " ".join(TOKEN_PATTERN.findall(text.casefold()))

def mentions(text, phrase):
    return f" {tokens(phrase)} " in f" {tokens(text)} "

def find_role(text):
    return next((role for role, aliases in ROLE_ALIASES.items()
                 if any(mentions(text, alias) for alias in aliases)), None)

def find_concepts(text):
    return frozenset(concept for concept, aliases in CONCEPTS.items()
                     if any(mentions(text, alias) for alias in aliases))

@dataclass(frozen=True)
class Resource:
    id: str
    title: str
    summary: str
    roles: tuple
    concepts: frozenset

class ResourceIndex:
    def __init__(self, path):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.resources = []
        ids = set()
        for item in raw:
            concepts = frozenset(item["concepts"])
            roles = tuple(item["roles"])
            if (not item["id"] or item["id"] in ids or not item["title"]
                    or not item["summary"] or not concepts or concepts - CONCEPTS.keys()
                    or not roles or set(roles) - ROLE_ALIASES.keys()):
                raise ValueError("Invalid catalogue record")
            self.resources.append(Resource(item["id"], item["title"], item["summary"], roles, concepts))
            ids.add(item["id"])
        if not self.resources:
            raise ValueError("The catalogue is empty")

    def search(self, query, role=None, limit=3):
        concepts = find_concepts(query)
        ranked = []
        for resource in self.resources:
            if role and role not in resource.roles:
                continue
            overlap = concepts & resource.concepts
            if overlap or (role and not concepts):
                score = len(overlap) / len(concepts | resource.concepts) if concepts else 0
                ranked.append((score, resource))
        ranked.sort(key=lambda match: (-match[0], match[1].id))
        return [resource for _, resource in ranked[:limit]]
