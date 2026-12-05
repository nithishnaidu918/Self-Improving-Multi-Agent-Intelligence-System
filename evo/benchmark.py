"""Paired comparisons on held-out goals, plus a missing-evidence control."""
from pathlib import Path
from tempfile import TemporaryDirectory

from evo.contracts import SAMPLE, Source, Task
from evo.storage import Store
from evo.workflow import run_task

CASES = [
    ("Meeting assistants", SAMPLE, "Choose a pilot segment for an AI meeting assistant using the competitor briefs.",
     "Fieldnote", "RelayScribe"),
    ("Documentation search", Task(goal="Evaluate documentation search for support teams.", sources=[
        Source(title="Search queue · simulated", text="Support teams reported that documentation search missed exact error messages."),
        Source(title="Interview notes · simulated", text="Support engineers use documentation search to locate resolved incidents.")]),
     "Compare pilot options for improving documentation search in support teams.", "error messages", "resolved incidents"),
    ("Course feedback", Task(goal="Evaluate course feedback tools for instructors.", sources=[
        Source(title="Instructor notes · simulated", text="Instructors need course feedback grouped by lesson so they can revise exercises."),
        Source(title="Learner notes · simulated", text="Learners provide more course feedback when forms take under two minutes.")]),
     "Design an experiment for course feedback collection by instructors.", "exercises", "two minutes"),
]


def benchmark(engine=None):
    rows = []
    with TemporaryDirectory() as path:
        for i, (name, seed, goal, first, second) in enumerate(CASES):
            seed = seed.model_copy(update={"mode":"local","output":"brief"})
            store = Store(str(Path(path) / f"case-{i}.db"))
            run_task(seed, store, engine)
            held = seed.model_copy(update={"goal": goal})
            baseline = run_task(held.model_copy(update={"use_memory": False}), store, engine)
            # The cold comparison must not supply the warm run's lessons.
            warm_store = Store(str(Path(path) / f"warm-{i}.db"))
            run_task(seed, warm_store, engine)
            warm = run_task(held, warm_store, engine)
            text = " ".join(f["quote"] for f in warm["report"]["findings"])
            rows.append({"case": name, "cold_first": baseline["attempts"][0]["score"],
                         "warm_first": warm["attempts"][0]["score"], "cold_attempts": len(baseline["attempts"]),
                         "warm_attempts": len(warm["attempts"]), "expected_evidence": all(t in text for t in (first, second)),
                         "memory_hits": len(warm["memory"]), "accepted": warm["status"] == "accepted"})
        negative = run_task(Task(goal="Analyze freight operations from missing evidence.", output="brief", mode="local"), store, engine)
    return {"cases": rows, "control": {"case": "Missing evidence", "status": negative["status"]},
            "passed": all(r["expected_evidence"] and r["accepted"] and r["warm_first"] > r["cold_first"]
                          for r in rows) and negative["status"] == "needs_review"}


if __name__ == "__main__":
    import json
    result = benchmark()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
