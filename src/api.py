"""
FastAPI layer over the SkillGraph knowledge graph (read-only, first draft).

Run from the project root:
    uvicorn src.api:app --reload
Interactive docs: http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.matching import group_person_skills, local_id, match_job
from src.query_runner import QueryRunner


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class Evidence(BaseModel):
    name: str
    type: str                      # "Certification" | "Project" | "Evidence"
    issuingOrganization: str | None   # e.g. "Deep Learning AI"
    completionDate: str | None        # ISO 8601 datetime, e.g. "2026-10-22T00:00:00"
    credentialURL: str | None


class PersonSummary(BaseModel):
    id: str                        # e.g. "Antika"
    name: str


class JobSummary(BaseModel):
    id: int                        # posting id
    title: str                     # "SAP – Data Scientist (India)"
    company: str
    role: str
    location: str


class PersonSkill(BaseModel):
    id: str
    name: str
    evidence: list[Evidence]


class MissingSkill(BaseModel):
    id: str
    name: str


class PersonProfile(PersonSummary):
    skills: list[PersonSkill]


class JobMatch(BaseModel):
    job: JobSummary
    matched_count: int
    required_count: int
    match_percent: float           # matched / required × 100
    matched_skills: list[PersonSkill]
    missing_skills: list[MissingSkill]


class JobMatchSummary(BaseModel):
    job: JobSummary
    matched_count: int
    required_count: int
    match_percent: float


class PersonMatches(BaseModel):
    person: PersonSummary
    matches: list[JobMatchSummary]  # best match first


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

def create_app(runner: QueryRunner | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Build the graph once at startup; every request reads from it.
        app.state.runner = runner or QueryRunner()
        yield

    app = FastAPI(title="SkillGraph API", version="0.1.0", lifespan=lifespan)

    # Allow the React dev servers (Vite 5173, CRA/Next 3000) to call the API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    def _runner(request: Request) -> QueryRunner:
        return request.app.state.runner

    def _jobs(request: Request) -> list[JobSummary]:
        return [
            JobSummary(id=int(r["postingId"]), title=r["label"], company=r["company"],
                       role=r["role"], location=r["location"])
            for r in _runner(request).jobs()
        ]

    def _person(request: Request, person_id: str) -> PersonSummary:
        for r in _runner(request).people():
            if local_id(r["person"]) == person_id:
                return PersonSummary(id=person_id, name=r["label"])
        raise HTTPException(404, f"Unknown person '{person_id}'")

    def _match(request: Request, person_id: str, job: JobSummary) -> JobMatch:
        runner_ = _runner(request)
        skills = group_person_skills(runner_.person_skills(person_id))
        result = match_job(skills, runner_.job_skill_requirements(job.id))
        return JobMatch(job=job, **result)

    @app.get("/people", response_model=list[PersonSummary])
    def list_people(request: Request):
        return [PersonSummary(id=local_id(r["person"]), name=r["label"])
                for r in _runner(request).people()]

    @app.get("/jobs", response_model=list[JobSummary])
    def list_jobs(request: Request):
        return _jobs(request)

    @app.get("/people/{person_id}", response_model=PersonProfile)
    def get_person(person_id: str, request: Request):
        person = _person(request, person_id)
        skills = group_person_skills(_runner(request).person_skills(person_id))
        return PersonProfile(**person.model_dump(), skills=list(skills.values()))

    @app.get("/people/{person_id}/matches", response_model=PersonMatches)
    def person_matches(person_id: str, request: Request):
        """Match summary of one person against every job, best match first."""
        person = _person(request, person_id)
        matches = [
            JobMatchSummary(**_match(request, person_id, job).model_dump(
                include={"job", "matched_count", "required_count", "match_percent"}))
            for job in _jobs(request)
        ]
        matches.sort(key=lambda m: (-m.match_percent, -m.matched_count, m.job.id))
        return PersonMatches(person=person, matches=matches)

    @app.get("/people/{person_id}/matches/{job_id}", response_model=JobMatch)
    def person_job_match(person_id: str, job_id: int, request: Request):
        """Matched and missing skills of one person for one job."""
        _person(request, person_id)
        job = next((j for j in _jobs(request) if j.id == job_id), None)
        if job is None:
            raise HTTPException(404, f"Unknown job '{job_id}'")
        return _match(request, person_id, job)

    return app


app = create_app()
