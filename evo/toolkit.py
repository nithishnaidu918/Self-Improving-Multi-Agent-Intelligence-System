"""Shared inputs and implementations for Evo's direct and MCP tools."""
from pydantic import Field

from evo import papers, research
from evo.contracts import Input, Report, Source, Task


class EvidenceQuery(Input):
    goal: str = Field(min_length=1, max_length=8000)
    sources: list[Source] = Field(max_length=20)


class PaperQuery(Input):
    goal: str = Field(min_length=1, max_length=2000)
    broaden: bool = False


class ReviewQuery(Input):
    goal: str = Field(min_length=12, max_length=2000)
    sources: list[Source] = Field(max_length=20)
    report: Report


def evaluate_brief(goal, sources, report):
    from evo.agents import evaluate
    return evaluate(Task(goal=goal, sources=sources), report)


TOOLS = {
    "search_sources": (EvidenceQuery, research.search_sources, "Rank the supplied notes and return the closest match."),
    "compare_sources": (EvidenceQuery, research.compare_sources, "Compare up to four ranked evidence notes."),
    "search_papers": (PaperQuery, papers.collect, "Find paper records with identifiers, years and source links."),
    "evaluate_brief": (ReviewQuery, evaluate_brief, "Run Evo's five decision-brief checks against the supplied evidence."),
}


def catalog():
    return [{"name":name, "description":description, "inputSchema":schema.model_json_schema(),
             "annotations":{"readOnlyHint":True}} for name,(schema,_,description) in TOOLS.items()]


def call(name, arguments):
    schema, function, _ = TOOLS[name]
    return function(**schema.model_validate(arguments).model_dump())
