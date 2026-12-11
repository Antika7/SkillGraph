# SkillGraph

A semantic career-intelligence prototype. It models people, skills, evidence and job postings as an **RDF knowledge graph**, queries them with **SPARQL 1.1**, and exposes the results through a **FastAPI** service. It answers one question: *how well do my skills match a given job, and what am I missing?*

![Conceptual schema](SkillGraph-conceptualSchema.png)

> **Status:** Phase 1 (knowledge-graph foundation) and a first-draft API are done. Proficiency levels, weighted scoring, reasoning and validation are the next steps (see [Roadmap](#roadmap)).

## Why a knowledge graph?

Skills are not a flat list. RAG is a kind of Generative AI. SPARQL belongs to the Semantic Web. A TensorFlow user is partly qualified for a PyTorch role. A graph represents these relationships directly, so they can be queried and reasoned over instead of being hard-coded into matching logic.

> **Note:** I really just wanted to learn knowledge graphs and SPARQL, and this project is my excuse to `SELECT *` from my own career.

## Architecture

```
data/*.csv ──► graph_builder.py ──► RDF graph (rdflib) ◄── ontology/skillgraph.ttl (OWL)
                                         │
                       queries/*.rq ─────┤  SPARQL 1.1
                                         ▼
                                  query_runner.py ──► matching.py ──► api.py (FastAPI)
```

| Layer | File | Responsibility |
|---|---|---|
| Ontology | [ontology/skillgraph.ttl](ontology/skillgraph.ttl) | OWL classes and properties (authored in WebProtégé) |
| Data | [data/](data/) | Editable CSVs: `people.csv`, `jobs.csv`, `evidence.csv` |
| Builder | [src/graph_builder.py](src/graph_builder.py) | Loads the ontology and turns CSV rows into RDF individuals |
| Queries | [queries/](queries/) | SPARQL kept in standalone `.rq` files, never inlined in Python |
| Runner | [src/query_runner.py](src/query_runner.py) | Loads a `.rq` file, binds parameters, returns rows as dicts |
| Matching | [src/matching.py](src/matching.py) | Exact-match job scoring (matched / missing skills) |
| API | [src/api.py](src/api.py) | Read-only REST endpoints with Pydantic response models |

### Data model

```
Person ─hasSkillAssessment→ SkillAssessment ─assessedSkill→ Skill
                                  └─demonstratedBy→ Evidence (Certification | Project)

Job ─hasRequirement→ SkillRequirement ─forSkill→ Skill
 ├─postedBy→ Company     ├─hasRole→ Role     └─locatedIn→ PostingLocation

Skill ─subSkillOf→ Skill        Skill ─relatedTo→ Skill
```

Assessments are reified as their own nodes (rather than a direct `Person → Skill` edge) so that evidence, and later proficiency level, date and source, can attach to the claim.

## Getting started

Requires Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest httpx

pytest                                   # 34 tests
python -m src.graph_builder              # writes data/skillgraph_built.ttl
uvicorn src.api:app --reload             # http://127.0.0.1:8000/docs
```

## API

| Endpoint | Returns |
|---|---|
| `GET /people` | All people |
| `GET /jobs` | All job postings |
| `GET /people/{id}` | A profile: skills with their evidence (certification issuer, date, URL) |
| `GET /people/{id}/matches` | Match summary against every job, best first |
| `GET /people/{id}/matches/{job_id}` | Matched and missing skills for one job |

Example (`GET /people/Antika/matches/2`): the job requires RAG and Python. The person has RAG and lacks Python, so the response shows a 50% match, with RAG listed under `matched_skills` along with its certification and Python under `missing_skills`.

## Example SPARQL

[queries/job_skill_requirements.rq](queries/job_skill_requirements.rq) and [queries/person_skills.rq](queries/person_skills.rq) are the main ones. Parameters such as `?postingId` and `?person` are passed in from Python as `initBindings`, so the query files stay free of string interpolation.

## Testing

`tests/test_graph.py` covers graph construction, the skill hierarchy, rebuild determinism and SPARQL results. `tests/test_api.py` covers each endpoint, including 404s and sort order, using FastAPI's `TestClient`.

## Design decisions

- **The graph is the source of truth.** CSVs are only an input format. Adding a job or skill means editing a CSV, not code.
- **SPARQL lives in `.rq` files.** It can be read, tested and swapped without touching Python.
- **A thin `QueryRunner` boundary.** Everything goes through one class, so the in-memory rdflib store can later be replaced by Apache Jena Fuseki, and natural-language-to-SPARQL can later be added on top.
- **Exact and related matches are kept separate.** Related skills will give partial relevance but never count as a full match.

## Known limitations

- The ontology uses WebProtégé-generated URIs, and the builder and queries refer to them by ID. They should be re-minted with readable names.
- `subSkillOf` and `relatedTo` are added by the builder instead of being declared in the ontology file, and no OWL axioms are defined yet.
- Matching is exact-skill only. It has no proficiency, weights or related-skill credit.
- `queries/skill_gaps.rq` and `queries/missing_skills.rq` are placeholders.
- The dataset is synthetic

## Roadmap

1. Re-mint the ontology with readable URIs and declare `subSkillOf` (transitive), `relatedTo` (symmetric), `prerequisiteOf` and domain axioms.
2. Add proficiency (1–5), importance weights and mandatory/preferred flags, then a weighted readiness score.
3. Semantic matching over the hierarchy, with exact and related coverage reported separately.
4. SHACL validation (`pyshacl`) and OWL-RL reasoning (`owlrl`).
5. A skill taxonomy in SKOS, linked to ESCO or Wikidata.
6. Apache Jena Fuseki as the triplestore, with named graphs.
7. A React and Cytoscape.js graph explorer.
8. Job-description skill extraction and natural-language-to-SPARQL.

## Tech stack

Python · RDFLib · RDF/Turtle · OWL · SPARQL 1.1 · FastAPI · Pydantic · pytest
