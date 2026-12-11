"""
First-draft job matching: how many of a job's required skills does a person have?

Exact skill match only (same skill node). No proficiency, weights or related-skill credit yet.
"""

from typing import Any


def local_id(uri: str) -> str:
    """'http://example.org/skillgraph#Antika' → 'Antika'."""
    return uri.rsplit("#", 1)[-1]


_EVIDENCE_TYPES = {
    "RB8o7fo5MKbQGKuGC1s607N": "Certification",
    "RnFq7mEnZFfcjSxmVDYcr0": "Project",
}


def group_person_skills(rows: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    """Collapse (skill, evidence) rows into {skill_uri: {id, name, evidence[]}}."""
    skills: dict[str, dict[str, Any]] = {}
    for r in rows:
        entry = skills.setdefault(r["skill"], {
            "id": local_id(r["skill"]),
            "name": r["skillLabel"],
            "evidence": [],
        })
        if r.get("evidence"):
            kind = _EVIDENCE_TYPES.get(r.get("evidenceType", "").rsplit("/", 1)[-1], "Evidence")
            entry["evidence"].append({
                "name": r["evidenceLabel"],
                "type": kind,
                # Optional in the graph: absent → None (serialised as JSON null).
                "issuingOrganization": r.get("issuingOrganization"),
                "completionDate": r.get("completionDate"),
                "credentialURL": r.get("credentialURL"),
            })
    return skills


def match_job(
    person_skills: dict[str, dict[str, Any]],
    requirements: list[dict[str, str]],
) -> dict[str, Any]:
    """Split a job's required skills into the ones the person has and the ones missing."""
    matched, missing = [], []
    for req in requirements:
        own = person_skills.get(req["skill"])
        if own:
            matched.append({**own})
        else:
            missing.append({"id": local_id(req["skill"]), "name": req["skillLabel"]})

    total = len(requirements)
    return {
        "matched_count": len(matched),
        "required_count": total,
        "match_percent": round(100 * len(matched) / total, 1) if total else 0.0,
        "matched_skills": matched,
        "missing_skills": missing,
    }
