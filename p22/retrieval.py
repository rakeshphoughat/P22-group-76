"""FAISS-backed vector retrieval over permitted aptitude and interview resources."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import faiss
import numpy as np

from p22.storage import PlacementDatabase

# Aliases map everyday descriptions and technical terms to canonical concepts.
CONCEPTS: dict[str, tuple[str, ...]] = {
    "sql": ("sql", "database", "databases", "queries", "relational", "joins", "window functions"),
    "visualization": ("visualization", "chart", "charts", "graphs", "dashboard", "dashboards"),
    "statistics": ("statistics", "probability", "hypothesis testing", "sampling", "bias", "inference"),
    "sorting": ("sorting", "sort", "order items", "putting things in order"),
    "searching": ("searching", "binary search", "finding items quickly", "find items quickly"),
    "api": ("api", "apis", "http", "web services", "rest", "endpoint", "pagination"),
    "behavioral": ("behavioral", "behavioural", "teamwork", "star method", "conflict"),
    "spreadsheets": ("spreadsheets", "spreadsheet", "excel", "pivot tables", "pivot table"),
    "quantitative": (
        "quantitative",
        "quant",
        "aptitude",
        "percentages",
        "percentage",
        "ratios",
        "ratio",
        "profit",
        "time and work",
        "speed and distance",
        "arithmetic",
    ),
    "logical_reasoning": (
        "logical reasoning",
        "logic",
        "reasoning",
        "number series",
        "puzzles",
        "puzzle",
        "syllogisms",
        "data sufficiency",
        "seating arrangement",
    ),
    "verbal": (
        "verbal",
        "reading comprehension",
        "comprehension",
        "grammar",
        "critical reasoning",
        "passage",
    ),
    "algorithms": (
        "algorithms",
        "algorithm",
        "dsa",
        "data structures",
        "hash map",
        "two pointers",
        "sliding window",
        "complexity",
    ),
    "system_design": (
        "system design",
        "scalability",
        "caching",
        "cache",
        "rate limiting",
        "architecture",
    ),
}

ROLE_ALIASES: dict[str, tuple[str, ...]] = {
    "data analyst": ("data analyst", "data analysis", "analytics"),
    "backend developer": ("backend developer", "back end developer", "backend"),
    "software engineer": ("software engineer", "software engineering", "sde"),
}

CONCEPT_NAMES = tuple(CONCEPTS.keys())
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
VECTOR_DIM = 1024
CONCEPT_WEIGHT = 2.5
FREE_TEXT_MIN_SIMILARITY = 0.25
QUERY_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "can",
        "exercise",
        "exercises",
        "find",
        "for",
        "give",
        "help",
        "i",
        "in",
        "is",
        "learn",
        "me",
        "more",
        "my",
        "need",
        "of",
        "on",
        "or",
        "please",
        "practice",
        "resource",
        "resources",
        "show",
        "some",
        "switch",
        "the",
        "to",
        "want",
        "what",
        "with",
    }
)


def tokens(text: str) -> str:
    return " ".join(TOKEN_PATTERN.findall(text.casefold()))


def token_list(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.casefold())


def mentions(text: str, phrase: str) -> bool:
    return f" {tokens(phrase)} " in f" {tokens(text)} "


def find_role(text: str) -> str | None:
    return next(
        (
            role
            for role, aliases in ROLE_ALIASES.items()
            if any(mentions(text, alias) for alias in aliases)
        ),
        None,
    )


def find_concepts(text: str) -> frozenset[str]:
    return frozenset(
        concept
        for concept, aliases in CONCEPTS.items()
        if any(mentions(text, alias) for alias in aliases)
    )


def _stable_bucket(feature: str, buckets: int) -> int:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "little") % buckets


def _normalize_word(word: str) -> str:
    if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def encode_text(text: str, explicit_concepts: Iterable[str] = ()) -> np.ndarray:
    """Encode text and concepts into a deterministic L2-normalized float32 vector."""
    vec = np.zeros(VECTOR_DIM, dtype=np.float32)
    concept_offset = len(CONCEPT_NAMES)
    hash_buckets = VECTOR_DIM - concept_offset

    detected = find_concepts(text) | frozenset(explicit_concepts)
    for idx, concept in enumerate(CONCEPT_NAMES):
        if concept in detected:
            vec[idx] += CONCEPT_WEIGHT

    words = [_normalize_word(w) for w in token_list(text) if w not in QUERY_STOPWORDS]
    for word in words:
        vec[concept_offset + _stable_bucket(f"w:{word}", hash_buckets)] += 1.0

    for i in range(len(words) - 1):
        bigram = f"{words[i]}_{words[i + 1]}"
        vec[concept_offset + _stable_bucket(f"b:{bigram}", hash_buckets)] += 1.0

    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec

@dataclass(frozen=True)
class Resource:
    id: str
    title: str
    summary: str
    roles: tuple[str, ...]
    concepts: frozenset[str]
    category: str = "interview"
    difficulty: str = "intermediate"
    source: str = "custom"
    permitted: bool = True


class ResourceIndex:
    """Permitted-resource catalogue synced to SQLite and indexed in FAISS."""

    def __init__(
        self,
        path: str | Path,
        db: PlacementDatabase | None = None,
        faiss_index_path: str | Path | None = None,
    ):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("Catalogue must be a JSON array")

        self.db = db
        self.faiss_index_path = Path(faiss_index_path) if faiss_index_path else None
        self.resources: list[Resource] = []
        self.skipped_unpermitted: int = 0
        ids: set[str] = set()

        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("Invalid catalogue record")
            concepts = frozenset(item["concepts"])
            roles = tuple(item["roles"])
            permitted = bool(item.get("permitted", True))
            category = str(item.get("category", "interview")).strip().lower()
            difficulty = str(item.get("difficulty", "intermediate")).strip().lower()
            source = str(item.get("source", "custom")).strip()

            if (
                not item.get("id")
                or item["id"] in ids
                or not item.get("title")
                or not item.get("summary")
                or not concepts
                or concepts - CONCEPTS.keys()
                or not roles
                or set(roles) - ROLE_ALIASES.keys()
                or category not in {"aptitude", "interview"}
            ):
                raise ValueError("Invalid catalogue record")

            ids.add(item["id"])
            if not permitted:
                self.skipped_unpermitted += 1
                continue

            self.resources.append(
                Resource(
                    id=item["id"],
                    title=item["title"],
                    summary=item["summary"],
                    roles=roles,
                    concepts=concepts,
                    category=category,
                    difficulty=difficulty,
                    source=source,
                    permitted=True,
                )
            )

        if not self.resources:
            raise ValueError("The catalogue has no permitted resources")

        if self.db is not None:
            self.db.sync_resources(self.resources)
            stored = self.db.load_permitted_resources()
            self.resources = [Resource(**row) for row in stored]

        self._by_id: dict[str, Resource] = {res.id: res for res in self.resources}
        self.faiss_index = self._build_faiss_index()

    def _build_faiss_index(self) -> faiss.IndexFlatIP:
        matrix = np.vstack(
            [
                encode_text(
                    f"{res.title}. {res.summary} ({res.category}, {', '.join(res.roles)})",
                    explicit_concepts=res.concepts,
                )
                for res in self.resources
            ]
        ).astype(np.float32)
        index = faiss.IndexFlatIP(VECTOR_DIM)
        index.add(matrix)
        if self.faiss_index_path is not None:
            self.faiss_index_path.parent.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(self.faiss_index_path))
        return index

    def get_by_id(self, resource_id: str) -> Resource | None:
        return self._by_id.get(resource_id.upper())

    def stats(self) -> dict[str, int]:
        aptitude = sum(1 for r in self.resources if r.category == "aptitude")
        interview = sum(1 for r in self.resources if r.category == "interview")
        return {
            "total_permitted": len(self.resources),
            "aptitude": aptitude,
            "interview": interview,
            "skipped_unpermitted": self.skipped_unpermitted,
            "faiss_vectors": int(self.faiss_index.ntotal),
        }

    def has_semantic_match(self, query: str) -> bool:
        """Return True if query matches a concept or passes FAISS similarity threshold."""
        if find_concepts(query):
            return True
        query_vec = encode_text(query).reshape(1, VECTOR_DIM)
        scores, _ = self.faiss_index.search(query_vec, 1)
        return float(scores[0][0]) >= FREE_TEXT_MIN_SIMILARITY

    def search(
        self,
        query: str,
        role: str | None = None,
        limit: int = 3,
        category: str | None = None,
        exclude_ids: Iterable[str] = (),
    ) -> list[Resource]:
        """Retrieve permitted resources using FAISS vector similarity and role/concept filtering."""
        excluded = set(exclude_ids)
        concepts = find_concepts(query)
        query_vec = encode_text(query, explicit_concepts=concepts).reshape(1, VECTOR_DIM)
        scores, indices = self.faiss_index.search(query_vec, len(self.resources))

        ranked: list[tuple[float, float, Resource]] = []
        for raw_score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            resource = self.resources[int(idx)]
            if resource.id in excluded:
                continue
            if role and role not in resource.roles:
                continue
            if category and resource.category != category:
                continue

            overlap = concepts & resource.concepts
            if concepts:
                if not overlap:
                    continue
                jaccard = len(overlap) / len(concepts | resource.concepts)
                combined_score = float(raw_score) + jaccard
                ranked.append((combined_score, float(raw_score), resource))
            else:
                if role and not tokens(query):
                    ranked.append((0.0, 0.0, resource))
                elif role and float(raw_score) < FREE_TEXT_MIN_SIMILARITY:
                    # Browse-by-role mode when user only named a role.
                    ranked.append((float(raw_score), float(raw_score), resource))
                elif float(raw_score) >= FREE_TEXT_MIN_SIMILARITY:
                    ranked.append((float(raw_score), float(raw_score), resource))

        ranked.sort(key=lambda item: (-round(item[0], 6), item[2].id))
        return [item[2] for item in ranked[:limit]]
