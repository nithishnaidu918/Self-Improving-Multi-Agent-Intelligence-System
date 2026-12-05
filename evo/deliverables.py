"""Output selection and checks used by the coordinator."""
import re
from pathlib import Path

from pydantic import Field

from evo.contracts import Input


class Section(Input):
    heading: str = Field(min_length=2, max_length=180)
    content: str = Field(min_length=24, max_length=8000)


class WrittenAnswer(Input):
    conclusion: str = Field(min_length=12, max_length=1800)
    sections: list[Section] = Field(min_length=1, max_length=10)


class AnswerReview(Input):
    fulfills_request: bool
    concrete_details: bool
    revision: str = Field(min_length=5, max_length=900)


class ResearchNotes(Input):
    observations: list[str] = Field(max_length=5)
    assumptions: list[str] = Field(max_length=4)
    missing_evidence: list[str] = Field(max_length=4)


def kind(task):
    if task.output != "auto":
        return task.output
    goal = task.goal.lower()
    if re.search(r"\b(papers?|papars\w*|arxiv|bibliograph\w*|literature review|reading list)\b", goal) and (
            re.search(r"\b(collect|find|list|gather|research|search|recommend|review|show|get|give)\b",goal)
            or "reading list" in goal):
        return "papers"
    if (re.search(r"\b(zoom|video meeting|video conferenc\w*|meeting room|google meet)\b", goal)
        and re.search(r"\b(front\s*[- ]?end|ui|interface|prototype|mockup|web\s*app|clone|website)\b", goal)
        and re.search(r"\b(create|build|make|design|implement|generate|prototype|develop)\b",goal)):
        return "meeting"
    if task.mode == "local" or task.sources:
        return "brief"
    return "answer"


def plan(kind, goal):
    tasks = {
        "papers": ("Search arXiv and the verified bibliography for relevant works.", "Assemble a reading list with links, dates and annotations.", "Check identifiers, provenance and duplicate papers."),
        "meeting": ("Identify the meeting-room interactions requested.", "Produce a runnable standalone meeting-room frontend.", "Inspect the page structure and controls before delivery."),
        "answer": ("Identify the requested output and constraints.", "Write the requested deliverable directly, marking assumptions.", "Review the response against the goal and identify unsupported claims.")
    }[kind]
    return [{"owner":owner,"task":step} for owner,step in zip(("Research","Execution","Critic"),tasks)]


def meeting():
    return {"kind":"meeting","title":"Meeting-room frontend","filename":"meeting-room.html",
            "html":Path(__file__).with_name("templates").joinpath("meeting.html").read_text(encoding="utf-8")}


def checks(artifact, goal):
    if artifact["kind"] == "papers":
        rows = artifact["papers"]
        ids = [r["id"] for r in rows]
        criteria = artifact.get("constraints", {})
        count = criteria.get("count")
        sufficient = bool(rows) and (count is None or len(rows) == count)
        freshness = not criteria.get("latest") or artifact.get("live_available",False)
        return [
            ("matches", sufficient and freshness, 40, "Returned the requested number of works and checked live coverage when recency was requested."),
            ("links", bool(rows) and all(r["url"] == "https://arxiv.org/abs/"+r["id"] for r in rows), 30, "Each paper links to its source record."),
            ("metadata", bool(rows) and all(r["title"] and r["year"] and r["authors"] for r in rows), 20, "Records include title, authors and year."),
            ("unique", bool(rows) and len(set(ids)) == len(ids), 10, "Identifiers are unique.")]
    if artifact["kind"] == "meeting":
        html = artifact["html"]
        return [("document", "<!doctype html>" in html.lower(), 25, "Standalone HTML document."),
                ("controls", all(f'id="{c}"' in html for c in ("mic","camera","leave","rejoin")), 25, "Room and device controls are present."),
                ("chat", "onsubmit" in html and 'id="messages"' in html, 25, "Chat has an input and a submission handler."),
                ("layout", 'id="tiles"' in html and "@media" in html, 25, "Responsive participant layout.")]
    raise ValueError("Written responses require a goal-specific review.")


def brief(recommendation):
    return dict(recommendation=recommendation, findings=[], experiment="", decision_rule="", risk="")
