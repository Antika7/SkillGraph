"""API tests. Run: pytest tests/test_api.py"""

import pytest
from fastapi.testclient import TestClient

from src.api import create_app


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:  # builds the real graph from ontology + data/
        yield c


def test_people(client):
    assert client.get("/people").json() == [{"id": "Antika", "name": "Antika"}]


def test_jobs(client):
    jobs = client.get("/jobs").json()
    assert [j["id"] for j in jobs] == [1, 2, 3, 4, 5]
    assert jobs[0] == {"id": 1, "title": "SAP – Data Scientist (India)",
                       "company": "SAP", "role": "Data Scientist", "location": "India"}


def test_profile_has_skills_and_evidence(client):
    p = client.get("/people/Antika").json()
    by_name = {s["name"]: s for s in p["skills"]}
    assert set(by_name) == {"RAG", "Knowledge Graph", "AI Agents"}
    assert by_name["RAG"]["evidence"] == [{
        "name": "RAG_Certification",
        "type": "Certification",
        "issuingOrganization": "Deep Learning AI",
        "completionDate": "2026-10-22T00:00:00",
        "credentialURL": "https://learn.deeplearning.ai/",
    }]
    # Projects have no certificate metadata: the keys are present, with null values.
    assert by_name["Knowledge Graph"]["evidence"] == [{
        "name": "Knowledge_Graph_Project",
        "type": "Project",
        "issuingOrganization": None,
        "completionDate": None,
        "credentialURL": None,
    }]


def test_job_match_evidence_includes_certificate_fields(client):
    m = client.get("/people/Antika/matches/1").json()          # job 1 requires RAG
    ev = m["matched_skills"][0]["evidence"][0]
    assert ev["issuingOrganization"] == "Deep Learning AI"
    assert ev["completionDate"] == "2026-10-22T00:00:00"
    assert ev["credentialURL"] == "https://learn.deeplearning.ai/"


def test_job2_is_half_matched(client):
    m = client.get("/people/Antika/matches/2").json()
    assert (m["matched_count"], m["required_count"], m["match_percent"]) == (1, 2, 50.0)
    assert [s["name"] for s in m["matched_skills"]] == ["RAG"]
    assert [s["name"] for s in m["missing_skills"]] == ["Python"]


def test_job4_is_fully_matched(client):
    m = client.get("/people/Antika/matches/4").json()
    assert m["match_percent"] == 100.0 and m["missing_skills"] == []


def test_matches_sorted_best_first(client):
    r = client.get("/people/Antika/matches").json()
    pct = [m["match_percent"] for m in r["matches"]]
    assert pct == sorted(pct, reverse=True)
    assert r["matches"][0]["job"]["id"] == 4          # 2/2
    assert r["matches"][-1]["match_percent"] == 0.0   # SQL job


def test_unknown_person_and_job_404(client):
    assert client.get("/people/Nobody").status_code == 404
    assert client.get("/people/Nobody/matches").status_code == 404
    assert client.get("/people/Antika/matches/999").status_code == 404
