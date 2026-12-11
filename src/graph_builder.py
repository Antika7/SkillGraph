"""
Builds the SkillGraph RDF knowledge graph by combining the OWL ontology
with structured data from the CSV files in data/.

Outputs a merged Turtle file that query_runner.py and the FastAPI layer
can load directly.
"""

import csv
from pathlib import Path

from rdflib import XSD, Graph, Literal, Namespace, RDF, RDFS, OWL

# ---------------------------------------------------------------------------
# Namespace declarations
# ---------------------------------------------------------------------------

SG = Namespace("http://example.org/skillgraph#")

# WebProtege-generated URIs for classes and properties defined in the ontology.
# Keeping them as named constants avoids scattering magic strings through the code.
_WP = Namespace("http://webprotege.stanford.edu/")

# OWL classes
CLS_PERSON          = _WP["RCaKPTTdWfAs0viHtvTNNOD"]
CLS_SKILL           = _WP["RDypR0oXIRMztqgVRB70kK2"]
CLS_SKILL_ASSESSMENT= _WP["R7dx4wW6k4bVNkiFx4bNDBp"]
CLS_JOB             = _WP["R7gOaNLr1oaCPKINYsyjUE3"]
CLS_SKILL_REQ       = _WP["Rd5h1EkNoapF4HDJVAkK5T"]
CLS_EVIDENCE        = _WP["RBtxYP3KwEAeEWhxucormSQ"]
CLS_CERTIFICATION   = _WP["RB8o7fo5MKbQGKuGC1s607N"]
CLS_PROJECT         = _WP["RnFq7mEnZFfcjSxmVDYcr0"]
CLS_COMPANY         = _WP["R8mW0sX9xxz2mRLUdaYzkSU"]
CLS_ROLE            = _WP["RaaMBrYu1F8fLIHz51WEgK"]
CLS_LOCATION        = _WP["R850RLTkb480mMf4hrIAXaM"]

# Object properties
PROP_HAS_SKILL_ASSESSMENT = _WP["RxJifLnOHA3mZWR4RgHIAy"]  # Person → SkillAssessment
PROP_ASSESSED_SKILL       = _WP["R7LyjAE2TvTqWHAy7SzrB7S"]  # SkillAssessment → Skill
PROP_DEMONSTRATED_BY      = _WP["R98j8kQcrxi6ZB2A2Lf2Zqz"]  # SkillAssessment → Evidence
PROP_HAS_REQUIREMENT      = _WP["ReG3hMOPxxWJI999V4chCt"]   # Job → SkillRequirement
PROP_FOR_SKILL            = _WP["R8iGC4wfQqZsUx25RbbBSzB"]  # SkillRequirement → Skill
PROP_HAS_ROLE             = _WP["R8tBlXHeZ63drWVeAiOEqsO"]  # Job → Role
PROP_POSTED_BY            = _WP["RDQ8xIbuomujIP8J1sjRJEf"]  # Job → Company
PROP_LOCATED_IN           = _WP["R7oVpx9Xuk6tENsOW2rDbfU"]  # Job → PostingLocation

# Data properties
PROP_POSTING_ID           = _WP["RD120B3fNevHZJxXaCySJP4"]  # Job → integer
PROP_ISSUING_ORG          = _WP["RBZxXnLZAJDaD2Dw6UGwtxA"]  # Evidence → string
PROP_COMPLETION_DATE      = _WP["RCno7C0yTETeKiqQJd1HJ4A"]  # Evidence → dateTime
PROP_CREDENTIAL_URL       = _WP["RXBI2l17EuUtdz5SICjlzG"]   # Evidence → anyURI

# sg: properties added by this builder (not in the WebProtege ontology)
PROP_SUB_SKILL_OF  = SG["subSkillOf"]   # Skill → parent Skill
PROP_RELATED_TO    = SG["relatedTo"]    # Skill ↔ sibling Skill


def _slug(text: str) -> str:
    """Convert a human-readable label into a URI-safe local name."""
    return text.strip().replace(" ", "_").replace("/", "_").replace("-", "_")


class GraphBuilder:
    """
    Loads the OWL ontology and populates the graph with individuals
    derived from people.csv, jobs.csv, and evidence.csv.
    """

    def __init__(self, ontology_path: Path, data_dir: Path):
        self.ontology_path = ontology_path
        self.data_dir = data_dir
        self.g = Graph()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self) -> Graph:
        """Return the fully populated RDF graph."""
        self._load_ontology()
        self._declare_sg_properties()
        self._add_evidence()
        self._add_people()
        self._add_jobs()
        self._add_skill_hierarchy()
        return self.g

    def save(self, output_path: Path) -> None:
        """Serialise the graph to a Turtle file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.g.serialize(destination=str(output_path), format="turtle")
        print(f"Graph saved → {output_path}  ({len(self.g)} triples)")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load_ontology(self) -> None:
        self.g.parse(str(self.ontology_path), format="turtle")
        self.g.bind("sg", SG)
        self.g.bind("wp", _WP)

    def _declare_sg_properties(self) -> None:
        """Register the two skill-relationship properties we add in sg: space."""
        for prop in (PROP_SUB_SKILL_OF, PROP_RELATED_TO):
            self.g.add((prop, RDF.type, OWL.ObjectProperty))
            self.g.add((prop, RDFS.domain, CLS_SKILL))
            self.g.add((prop, RDFS.range, CLS_SKILL))
        self.g.add((PROP_SUB_SKILL_OF, RDFS.label, Literal("subSkillOf", lang="en")))
        self.g.add((PROP_RELATED_TO,   RDFS.label, Literal("relatedTo",  lang="en")))

    def _add_evidence(self) -> None:
        """Create Evidence individuals from evidence.csv."""
        with open(self.data_dir / "evidence.csv", newline="") as fh:
            for row in csv.DictReader(fh):
                ev_id  = _slug(row["evidence"])
                ev_uri = SG[ev_id]
                ev_cls = {
                    "Certification": CLS_CERTIFICATION,
                    "Project":       CLS_PROJECT,
                }.get(row["type"].strip(), CLS_EVIDENCE)

                self.g.add((ev_uri, RDF.type,    ev_cls))
                self.g.add((ev_uri, RDFS.label,  Literal(row["evidence"])))

                if row.get("issuingOrganization", "").strip():
                    self.g.add((ev_uri, PROP_ISSUING_ORG,
                                Literal(row["issuingOrganization"].strip())))
                if row.get("completionDate", "").strip():
                    self.g.add((ev_uri, PROP_COMPLETION_DATE,
                                Literal(row["completionDate"].strip(),
                                        datatype=XSD.dateTime)))
                if row.get("credentialURL", "").strip():
                    self.g.add((ev_uri, PROP_CREDENTIAL_URL,
                                Literal(row["credentialURL"].strip(),
                                        datatype=XSD.anyURI)))

    def _add_people(self) -> None:
        """
        Create Person, Skill, and SkillAssessment individuals from people.csv.

        Each row is one assessed skill: the person → SkillAssessment → Skill
        chain, with the named Evidence node linked via demonstratedBy.
        """
        with open(self.data_dir / "people.csv", newline="") as fh:
            for row in csv.DictReader(fh):
                person_name = row["person"].strip()
                skill_name  = row["skill"].strip()
                ev_name     = row["evidence"].strip()

                person_uri     = SG[_slug(person_name)]
                skill_uri      = SG[f"skill_{_slug(skill_name)}"]
                assessment_uri = SG[f"assessment_{_slug(person_name)}_{_slug(skill_name)}"]
                ev_uri         = SG[_slug(ev_name)]

                self.g.add((person_uri, RDF.type,   CLS_PERSON))
                self.g.add((person_uri, RDFS.label, Literal(person_name)))

                self.g.add((skill_uri, RDF.type,   CLS_SKILL))
                self.g.add((skill_uri, RDFS.label, Literal(skill_name)))

                self.g.add((assessment_uri, RDF.type,              CLS_SKILL_ASSESSMENT))
                self.g.add((assessment_uri, RDFS.label,            Literal(f"{person_name}_{skill_name}")))
                self.g.add((assessment_uri, PROP_ASSESSED_SKILL,   skill_uri))
                self.g.add((assessment_uri, PROP_DEMONSTRATED_BY,  ev_uri))

                self.g.add((person_uri, PROP_HAS_SKILL_ASSESSMENT, assessment_uri))


    def _add_jobs(self) -> None:
        """
        Create Job, Company, Role, PostingLocation, Skill, and SkillRequirement
        individuals from jobs.csv.

        One posting may appear on multiple rows (one skill per row).
        The Job node is shared; each skill produces its own SkillRequirement.
        """
        seen_jobs      : set[str] = set()
        seen_companies : set[str] = set()
        seen_roles     : set[str] = set()
        seen_locations : set[str] = set()

        with open(self.data_dir / "jobs.csv", newline="") as fh:
            for row in csv.DictReader(fh):
                pid           = row["postingId"].strip()
                company_name  = row["company"].strip()
                role_name     = row["role"].strip()
                location_name = row["location"].strip()
                skill_name    = row["skill"].strip()

                job_key      = f"job_{pid}"
                company_key  = f"company_{_slug(company_name)}"
                role_key     = f"role_{_slug(role_name)}"
                location_key = f"location_{_slug(location_name)}"

                job_uri      = SG[job_key]
                company_uri  = SG[company_key]
                role_uri     = SG[role_key]
                location_uri = SG[location_key]
                skill_uri    = SG[f"skill_{_slug(skill_name)}"]
                req_uri      = SG[f"req_{pid}_{_slug(skill_name)}"]

                if job_key not in seen_jobs:
                    label = f"{company_name} – {role_name} ({location_name})"
                    self.g.add((job_uri, RDF.type,       CLS_JOB))
                    self.g.add((job_uri, RDFS.label,     Literal(label)))
                    self.g.add((job_uri, PROP_POSTING_ID,
                                Literal(int(pid), datatype=XSD.integer)))
                    self.g.add((job_uri, PROP_POSTED_BY,  company_uri))
                    self.g.add((job_uri, PROP_HAS_ROLE,   role_uri))
                    self.g.add((job_uri, PROP_LOCATED_IN, location_uri))
                    seen_jobs.add(job_key)

                if company_key not in seen_companies:
                    self.g.add((company_uri, RDF.type,   CLS_COMPANY))
                    self.g.add((company_uri, RDFS.label, Literal(company_name)))
                    seen_companies.add(company_key)

                if role_key not in seen_roles:
                    self.g.add((role_uri, RDF.type,   CLS_ROLE))
                    self.g.add((role_uri, RDFS.label, Literal(role_name)))
                    seen_roles.add(role_key)

                if location_key not in seen_locations:
                    self.g.add((location_uri, RDF.type,   CLS_LOCATION))
                    self.g.add((location_uri, RDFS.label, Literal(location_name)))
                    seen_locations.add(location_key)

                self.g.add((skill_uri, RDF.type,   CLS_SKILL))
                self.g.add((skill_uri, RDFS.label, Literal(skill_name)))

                self.g.add((req_uri, RDF.type,       CLS_SKILL_REQ))
                self.g.add((req_uri, RDFS.label,     Literal(f"req_{pid}_{skill_name}")))
                self.g.add((req_uri, PROP_FOR_SKILL, skill_uri))

                self.g.add((job_uri, PROP_HAS_REQUIREMENT, req_uri))

    def _add_skill_hierarchy(self) -> None:
        """
        Encode the skill taxonomy described in the PLAN (section 4).

        subSkillOf  – child is a specialisation of the parent.
        relatedTo   – sibling skills in the same domain (symmetric in intent).
        """
        # (child_label, parent_label)
        sub_skill_edges = [
            ("RAG",           "Generative AI"),
            ("AI Agents",     "Generative AI"),
            ("Knowledge Graph","Semantic Web"),
            ("SPARQL",        "Semantic Web"),
            ("Python",        "Programming"),
            ("SQL",           "Programming"),
        ]

        related_edges = [
            ("RAG",       "AI Agents"),
            ("RAG",       "Knowledge Graph"),
            ("SPARQL",    "Knowledge Graph"),
        ]

        for child_label, parent_label in sub_skill_edges:
            child_uri  = SG[f"skill_{_slug(child_label)}"]
            parent_uri = SG[f"skill_{_slug(parent_label)}"]
            for uri, label in ((child_uri, child_label), (parent_uri, parent_label)):
                self.g.add((uri, RDF.type,   CLS_SKILL))
                self.g.add((uri, RDFS.label, Literal(label)))
            self.g.add((child_uri, PROP_SUB_SKILL_OF, parent_uri))

        for a_label, b_label in related_edges:
            a_uri = SG[f"skill_{_slug(a_label)}"]
            b_uri = SG[f"skill_{_slug(b_label)}"]
            self.g.add((a_uri, PROP_RELATED_TO, b_uri))
            self.g.add((b_uri, PROP_RELATED_TO, a_uri))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def build_graph(
    ontology_path: Path | None = None,
    data_dir: Path | None = None,
) -> Graph:
    """Convenience wrapper used by query_runner and tests."""
    root = Path(__file__).parent.parent
    ontology_path = ontology_path or root / "ontology" / "skillgraph.ttl"
    data_dir      = data_dir      or root / "data"
    builder = GraphBuilder(ontology_path, data_dir)
    return builder.build()


if __name__ == "__main__":
    root    = Path(__file__).parent.parent
    ont     = root / "ontology" / "skillgraph.ttl"
    data    = root / "data"
    out     = root / "data" / "skillgraph_built.ttl"

    gb = GraphBuilder(ont, data)
    gb.build()
    gb.save(out)
