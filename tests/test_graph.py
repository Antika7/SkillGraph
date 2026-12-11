"""
Tests for GraphBuilder (Phase 1) and QueryRunner.

Run from the project root:
    pytest tests/
"""

import pytest
from pathlib import Path
from rdflib import RDF, Literal, XSD

from src.graph_builder import (
    GraphBuilder,
    build_graph,
    CLS_PERSON,
    CLS_SKILL,
    CLS_JOB,
    CLS_SKILL_ASSESSMENT,
    CLS_SKILL_REQ,
    CLS_CERTIFICATION,
    CLS_PROJECT,
    PROP_HAS_SKILL_ASSESSMENT,
    PROP_ASSESSED_SKILL,
    PROP_HAS_REQUIREMENT,
    PROP_FOR_SKILL,
    PROP_POSTING_ID,
    PROP_SUB_SKILL_OF,
    PROP_RELATED_TO,
    SG,
)
from src.query_runner import QueryRunner

ROOT = Path(__file__).parent.parent


# ---------------------------------------------------------------------------
# Shared fixtures (session-scoped so the graph is built once)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def graph():
    return build_graph(
        ontology_path=ROOT / "ontology" / "skillgraph.ttl",
        data_dir=ROOT / "data",
    )


@pytest.fixture(scope="session")
def runner(graph):
    return QueryRunner(graph=graph, queries_dir=ROOT / "queries")


# ---------------------------------------------------------------------------
# GraphBuilder – structural tests
# ---------------------------------------------------------------------------

class TestGraphBuilder:

    def test_graph_has_triples(self, graph):
        assert len(graph) > 50

    # Persons

    def test_antika_exists_as_person(self, graph):
        assert (SG["Antika"], RDF.type, CLS_PERSON) in graph

    def test_antika_has_three_assessments(self, graph):
        assessments = list(graph.objects(SG["Antika"], PROP_HAS_SKILL_ASSESSMENT))
        assert len(assessments) == 3

    def test_antika_skills_are_correct(self, graph):
        assessments = list(graph.objects(SG["Antika"], PROP_HAS_SKILL_ASSESSMENT))
        skill_uris = {str(graph.value(a, PROP_ASSESSED_SKILL)) for a in assessments}
        assert str(SG["skill_RAG"]) in skill_uris
        assert str(SG["skill_Knowledge_Graph"]) in skill_uris
        assert str(SG["skill_AI_Agents"]) in skill_uris

    # Skills

    def test_rag_is_a_skill(self, graph):
        assert (SG["skill_RAG"], RDF.type, CLS_SKILL) in graph

    def test_skills_have_labels(self, graph):
        from rdflib import RDFS
        for s in graph.subjects(RDF.type, CLS_SKILL):
            assert graph.value(s, RDFS.label) is not None, f"{s} has no label"

    # Evidence

    def test_rag_certification_is_certification(self, graph):
        assert (SG["RAG_Certification"], RDF.type, CLS_CERTIFICATION) in graph

    def test_knowledge_graph_project_is_project(self, graph):
        assert (SG["Knowledge_Graph_Project"], RDF.type, CLS_PROJECT) in graph

    # Jobs

    def test_five_jobs_created(self, graph):
        # Filter to sg: instances only; the loaded ontology also has a sample Job individual.
        sg_jobs = [s for s in graph.subjects(RDF.type, CLS_JOB)
                   if str(s).startswith(str(SG))]
        assert len(sg_jobs) == 5

    def test_job1_has_posting_id_1(self, graph):
        pid = graph.value(SG["job_1"], PROP_POSTING_ID)
        assert int(pid) == 1

    def test_job2_has_two_requirements(self, graph):
        reqs = list(graph.objects(SG["job_2"], PROP_HAS_REQUIREMENT))
        assert len(reqs) == 2

    def test_job1_requires_rag(self, graph):
        reqs = list(graph.objects(SG["job_1"], PROP_HAS_REQUIREMENT))
        required_skills = {str(graph.value(r, PROP_FOR_SKILL)) for r in reqs}
        assert str(SG["skill_RAG"]) in required_skills

    # Skill hierarchy

    def test_rag_subskill_of_generative_ai(self, graph):
        assert (SG["skill_RAG"], PROP_SUB_SKILL_OF, SG["skill_Generative_AI"]) in graph

    def test_ai_agents_subskill_of_generative_ai(self, graph):
        assert (SG["skill_AI_Agents"], PROP_SUB_SKILL_OF, SG["skill_Generative_AI"]) in graph

    def test_knowledge_graph_subskill_of_semantic_web(self, graph):
        assert (
            SG["skill_Knowledge_Graph"],
            PROP_SUB_SKILL_OF,
            SG["skill_Semantic_Web"],
        ) in graph

    def test_rag_related_to_ai_agents_bidirectional(self, graph):
        assert (SG["skill_RAG"], PROP_RELATED_TO, SG["skill_AI_Agents"]) in graph
        assert (SG["skill_AI_Agents"], PROP_RELATED_TO, SG["skill_RAG"]) in graph

    # Idempotency – rebuilding should give the same triple count

    def test_rebuild_gives_same_triple_count(self):
        g1 = build_graph(ROOT / "ontology" / "skillgraph.ttl", ROOT / "data")
        g2 = build_graph(ROOT / "ontology" / "skillgraph.ttl", ROOT / "data")
        assert len(g1) == len(g2)


# ---------------------------------------------------------------------------
# QueryRunner – functional tests
# ---------------------------------------------------------------------------

class TestQueryRunner:

    def test_job1_requires_rag(self, runner):
        rows = runner.job_requirements(1)
        skills = [r["skillLabel"] for r in rows]
        assert "RAG" in skills

    def test_job1_requires_exactly_one_skill(self, runner):
        rows = runner.job_requirements(1)
        assert len(rows) == 1

    def test_job2_requires_rag_and_python(self, runner):
        rows = runner.job_requirements(2)
        skills = {r["skillLabel"] for r in rows}
        assert skills == {"RAG", "Python"}

    def test_job3_requires_knowledge_graph_and_sparql(self, runner):
        rows = runner.job_requirements(3)
        skills = {r["skillLabel"] for r in rows}
        assert skills == {"Knowledge Graph", "SPARQL"}

    def test_job4_requires_ai_agents_and_rag(self, runner):
        rows = runner.job_requirements(4)
        skills = {r["skillLabel"] for r in rows}
        assert skills == {"AI Agents", "RAG"}

    def test_job5_requires_sql(self, runner):
        rows = runner.job_requirements(5)
        skills = [r["skillLabel"] for r in rows]
        assert "SQL" in skills

    def test_nonexistent_job_returns_empty(self, runner):
        assert runner.job_requirements(999) == []

    def test_results_include_job_label(self, runner):
        rows = runner.job_requirements(1)
        assert rows[0]["jobLabel"] == "SAP – Data Scientist (India)"

    def test_results_ordered_alphabetically(self, runner):
        rows = runner.job_requirements(2)
        labels = [r["skillLabel"] for r in rows]
        assert labels == sorted(labels)
