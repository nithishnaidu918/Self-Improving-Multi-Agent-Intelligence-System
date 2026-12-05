from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Source(Input):
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=12, max_length=6000)


class Task(Input):
    goal: str = Field(min_length=12, max_length=2000)
    sources: list[Source] = Field(default_factory=list, max_length=20)
    mode: Literal["auto", "local", "model"] = "auto"
    output: Literal["auto", "brief", "papers", "meeting", "answer"] = "auto"
    use_memory: bool = True
    max_attempts: int = Field(2, ge=1, le=3)


class Feedback(Input):
    priority: Literal["coverage", "experiment", "risk"]
    note: str = Field("", max_length=500)


SAMPLE = Task(mode="local", goal="Compare AI meeting assistants and propose a launch strategy for a small startup.", sources=[
    Source(title="Fieldnote · fictional competitor brief", text="Fieldnote sells searchable meeting transcripts to operations teams. It offers approval controls for shared notes, but interviewees described a lengthy onboarding process."),
    Source(title="RelayScribe · fictional competitor brief", text="RelayScribe targets multilingual meeting teams with translated captions. Buyers in this scenario asked for a clearer way to measure caption accuracy before purchase."),
    Source(title="Discovery interviews · simulated notes", text="Three pilot teams said they would test a meeting assistant if it could demonstrate accurate action items in a two-week trial. These interviews do not establish market size.")
])


class Step(Input):
    task: str = Field(min_length=3, max_length=400)
    owner: Literal["Research", "Execution", "Critic"]


class Plan(Input):
    steps: list[Step] = Field(min_length=1, max_length=8)


class Finding(Input):
    source: int = Field(ge=1, le=20)
    quote: str = Field(min_length=12, max_length=800)


class Report(Input):
    findings: list[Finding] = Field(max_length=10)
    recommendation: str = Field(min_length=12, max_length=2000)
    experiment: str = Field("", max_length=1500)
    risk: str = Field("", max_length=1500)
    decision_rule: str = Field("", max_length=1200)
