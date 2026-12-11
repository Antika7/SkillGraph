"""
Loads .rq files from queries/ and executes them against the RDF graph.

Usage:
    runner = QueryRunner()                        # builds graph from source files
    runner = QueryRunner(graph=existing_graph)    # reuse a pre-built graph

    rows = runner.job_requirements(posting_id=2)
    rows = runner.run("job_requirements.rq", posting_id=2)
"""

from pathlib import Path
from typing import Any

from rdflib import Graph, Literal, URIRef, XSD
from rdflib.term import Identifier

from src.graph_builder import SG, build_graph

_QUERIES_DIR = Path(__file__).parent.parent / "queries"


class QueryRunner:
    def __init__(
        self,
        graph: Graph | None = None,
        queries_dir: Path | None = None,
    ) -> None:
        self.g = graph if graph is not None else build_graph()
        self.queries_dir = queries_dir or _QUERIES_DIR

    # ------------------------------------------------------------------
    # Core execution
    # ------------------------------------------------------------------

    def run(
        self,
        filename: str,
        **bindings: Any,
    ) -> list[dict[str, str]]:
        """
        Execute a named .rq file and return results as a list of dicts.

        Keyword arguments become SPARQL initBindings; pass RDFLib term
        objects (Literal, URIRef) or plain Python scalars, which are
        auto-wrapped into Literals.

        Example:
            runner.run("job_requirements.rq", postingId=Literal(2, datatype=XSD.integer))
        """
        sparql = (self.queries_dir / filename).read_text()
        init = {k: _coerce(v) for k, v in bindings.items()}
        result = self.g.query(sparql, initBindings=init)
        return [
            {
                str(var): str(row[var])
                for var in result.vars
                if row[var] is not None
            }
            for row in result
        ]

    # ------------------------------------------------------------------
    # Named query methods – one per .rq file
    # ------------------------------------------------------------------

    def job_requirements(self, posting_id: int) -> list[dict[str, str]]:
        """
        Return all skills required by a job posting.

        Each dict has keys: jobLabel, skillLabel.
        """
        return self.run(
            "job_requirements.rq",
            postingId=Literal(posting_id, datatype=XSD.integer),
        )

    def people(self) -> list[dict[str, str]]:
        """Columns: person (URI), label."""
        return self.run("people.rq")

    def jobs(self) -> list[dict[str, str]]:
        """Columns: job, postingId, label, company, role, location."""
        return self.run("jobs.rq")

    def skills(self) -> list[dict[str, str]]:
        """Columns: skill (URI), label."""
        return self.run("all_skills.rq")

    def person_skills(self, person_id: str) -> list[dict[str, str]]:
        """One row per (skill, evidence). person_id is the local name, e.g. 'Antika'."""
        return self.run("person_skills.rq", person=URIRef(SG[person_id]))

    def job_skill_requirements(self, posting_id: int) -> list[dict[str, str]]:
        """Columns: skill (URI), skillLabel."""
        return self.run(
            "job_skill_requirements.rq",
            postingId=Literal(posting_id, datatype=XSD.integer),
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _coerce(value: Any) -> Any:
    """Wrap bare Python scalars into RDFLib Literals so initBindings work."""
    if isinstance(value, Identifier):  # URIRef/Literal are str subclasses; keep as-is
        return value
    if isinstance(value, (int,)):
        return Literal(value, datatype=XSD.integer)
    if isinstance(value, float):
        return Literal(value, datatype=XSD.decimal)
    if isinstance(value, str):
        return Literal(value)
    return value  # already an RDFLib term
