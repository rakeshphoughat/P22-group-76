"""Role-based skill-gap analysis and personalized practice recommendations."""

from __future__ import annotations

from dataclasses import dataclass

from p22.memory import Session
from p22.retrieval import Resource, ResourceIndex

ROLE_COMPETENCIES: dict[str, dict[str, str]] = {
    "data analyst": {
        "sql": "core",
        "visualization": "core",
        "statistics": "core",
        "spreadsheets": "core",
        "quantitative": "aptitude",
        "logical_reasoning": "aptitude",
        "behavioral": "recommended",
    },
    "backend developer": {
        "sql": "core",
        "api": "core",
        "algorithms": "core",
        "sorting": "core",
        "searching": "core",
        "system_design": "recommended",
        "quantitative": "aptitude",
        "logical_reasoning": "aptitude",
        "behavioral": "recommended",
    },
    "software engineer": {
        "algorithms": "core",
        "sorting": "core",
        "searching": "core",
        "api": "recommended",
        "system_design": "recommended",
        "quantitative": "aptitude",
        "logical_reasoning": "aptitude",
        "verbal": "aptitude",
        "behavioral": "recommended",
    },
}

PRIORITY_ORDER = {"weak": 0, "core": 1, "aptitude": 2, "recommended": 3}


@dataclass(frozen=True)
class SkillGapReport:
    role: str
    covered_skills: list[str]
    weak_skills: list[str]
    missing_skills: list[str]
    readiness_pct: int
    recommendations: list[tuple[str, Resource]]


def _completed_concepts(index: ResourceIndex, session: Session) -> set[str]:
    concepts: set[str] = set()
    for res_id in session.completed_resources:
        resource = index.get_by_id(res_id)
        if resource is not None:
            concepts |= set(resource.concepts)
    return concepts


def analyze_skill_gaps(
    index: ResourceIndex,
    session: Session,
    *,
    limit: int = 4,
) -> SkillGapReport | None:
    """Compare student profile against role competencies and recommend practice."""
    role = session.role
    if not role or role not in ROLE_COMPETENCIES:
        return None

    competencies = ROLE_COMPETENCIES[role]
    completed = _completed_concepts(index, session)
    effective_known = (session.known_skills | completed) - session.weak_skills

    covered = [skill for skill in competencies if skill in effective_known]
    weak = [skill for skill in competencies if skill in session.weak_skills]
    missing = [
        skill
        for skill in competencies
        if skill not in effective_known and skill not in session.weak_skills
    ]
    readiness_pct = round(100 * len(covered) / len(competencies))

    # Build prioritized gap targets: explicitly weak skills first, then missing core/aptitude/recommended.
    prioritized: list[tuple[int, str, str]] = []
    for skill in weak:
        prioritized.append((PRIORITY_ORDER["weak"], skill, f"Addresses weak area: {skill}"))
    for skill in missing:
        tier = competencies[skill]
        prioritized.append((PRIORITY_ORDER[tier], skill, f"Closes {tier} skill gap: {skill}"))
    prioritized.sort(key=lambda item: (item[0], item[1]))

    recommendations: list[tuple[str, Resource]] = []
    seen_ids: set[str] = set()
    for _, skill, reason in prioritized:
        matches = index.search(
            skill.replace("_", " "),
            role=role,
            limit=2,
            exclude_ids=session.completed_resources | seen_ids,
        )
        for res in matches:
            if res.id not in seen_ids:
                recommendations.append((reason, res))
                seen_ids.add(res.id)
                break
        if len(recommendations) >= limit:
            break

    return SkillGapReport(
        role=role,
        covered_skills=covered,
        weak_skills=weak,
        missing_skills=missing,
        readiness_pct=readiness_pct,
        recommendations=recommendations,
    )


def format_skill_gap_report(report: SkillGapReport) -> str:
    """Format a human-readable skill-gap analysis and practice plan."""
    covered_text = ", ".join(report.covered_skills) if report.covered_skills else "none yet"
    weak_text = ", ".join(report.weak_skills) if report.weak_skills else "none"
    missing_text = ", ".join(report.missing_skills) if report.missing_skills else "none"

    lines = [
        f"Skill-gap analysis for {report.role} (readiness: {report.readiness_pct}%):",
        f"- Covered skills: {covered_text}",
        f"- Weak areas: {weak_text}",
        f"- Missing skills: {missing_text}",
    ]
    if report.recommendations:
        lines.append("Recommended next practice:")
        for reason, res in report.recommendations:
            lines.append(
                f"- [{res.id}] {res.title} ({res.category}, {res.difficulty}) — {reason}. {res.summary}"
            )
    else:
        lines.append("Recommended next practice: All uncompleted resources for this role are already covered!")
    return "\n".join(lines)
