"""Two execution engines share the same nodes, routes and trace contract."""
import os
import time
from datetime import datetime, timezone
from typing import TypedDict
from uuid import uuid4

from evo import agents
from evo.contracts import Task


class State(TypedDict, total=False):
    task: Task
    memories: list
    actions: list
    plan: list
    evidence: list
    tool: str
    report: dict
    attempts: list
    trace: list


def run_task(task, store, engine=None):
    run_id = str(uuid4())
    created = datetime.now(timezone.utc).isoformat()
    engine = engine or os.getenv("EVO_ENGINE", "portable")
    initial = State(task=task, trace=[], attempts=[])

    def memory(s):
        memories = store.recall(task.goal) if task.use_memory else []
        actions = sorted({a for m in memories for a in m["actions"]})
        return {"memories": memories, "actions": actions}, f"Retrieved {len(memories)} related experiences."

    def planner(s):
        steps = agents.plan(task, s["actions"], s["memories"])
        return {"plan": steps}, f"Assigned {len(steps)} subtasks."

    def research(s):
        tool = "compare_sources" if "coverage" in s["actions"] else "search_sources"
        evidence = agents.lookup(task, tool)
        return {"evidence": evidence, "tool": tool}, f"{tool} returned {len(evidence)} notes."

    def execution(s):
        prior = s["attempts"][-1] if s["attempts"] else None
        report = agents.draft(task, s["evidence"], s["actions"], s["plan"], s["memories"], prior)
        return {"report": report}, f"Produced a brief with {len(report['findings'])} findings."

    def critic(s):
        checks = agents.evaluate(task, s["report"])
        score = sum(c["weight"] for c in checks if c["passed"])
        attempt = {"number": len(s["attempts"])+1, "tool": s["tool"], "actions": s["actions"],
                   "report": s["report"], "checks": checks, "score": score, "plan": s["plan"]}
        return {"attempts": [*s["attempts"], attempt]}, f"Scored {score}/100."

    def optimizer(s):
        failed = {c["key"] for c in s["attempts"][-1]["checks"] if not c["passed"]}
        changes = set(agents.POLICIES) & failed
        if failed & {"grounding", "relevance"}:
            changes.add("coverage")
        actions = sorted(set(s["actions"]) | changes)
        return {"actions": actions}, " ".join(agents.POLICIES[k] for k in sorted(changes))

    def route(s):
        last = s["attempts"][-1]
        if last["score"] == 100 or len(s["attempts"]) >= task.max_attempts or not task.sources:
            return "end"
        return "optimizer"

    roles = {"memory": ("Memory", memory), "planner": ("Planner", planner), "research": ("Research", research),
             "execution": ("Execution", execution), "critic": ("Critic", critic), "optimizer": ("Optimizer", optimizer)}

    def traced(name, fn):
        def invoke(s):
            start = time.perf_counter()
            updates, detail = fn(s)
            event = {"agent": name, "detail": detail, "attempt": len(s["attempts"])+1,
                     "task_id": run_id, "sequence": len(s["trace"])+1,
                     "elapsed_ms": round(1000*(time.perf_counter()-start), 2)}
            return {**updates, "trace": [*s["trace"], event]}
        return invoke

    nodes = {key: traced(role, fn) for key, (role, fn) in roles.items()}
    edges = {"memory": "planner", "planner": "research", "research": "execution",
             "execution": "critic", "optimizer": "planner"}
    if engine == "langgraph":
        from langgraph.graph import END, START, StateGraph
        graph = StateGraph(State)
        for key, fn in nodes.items():
            graph.add_node(key, fn)
        graph.add_edge(START, "memory")
        for src, dst in edges.items():
            graph.add_edge(src, dst)
        graph.add_conditional_edges("critic", route, {"end": END, "optimizer": "optimizer"})
        state = graph.compile().invoke(initial)
    elif engine == "portable":
        state = initial
        node = "memory"
        while node != "end":
            state.update(nodes[node](state))
            node = route(state) if node == "critic" else edges[node]
    else:
        raise ValueError("Unknown orchestration engine.")

    attempts = state["attempts"]
    best = max(attempts, key=lambda a: (a["score"], a["number"]))
    first_failures = {c["key"] for c in attempts[0]["checks"] if not c["passed"]}
    learned = sorted(c["key"] for c in best["checks"] if c["passed"] and c["key"] in
                     first_failures.intersection(best["actions"]))
    result = {"id": run_id, "created": created, "goal": task.goal, "mode": task.mode, "engine": engine,
              "sources": [s.model_dump() for s in task.sources], "status": "accepted" if best["score"] == 100 else "needs_review",
              "score": best["score"], "selected_attempt": best["number"], "report": best["report"],
              "attempts": attempts, "trace": state["trace"], "memory": state["memories"], "learned": learned,
              "unresolved": [c["key"] for c in best["checks"] if not c["passed"]],
              "feedback": None}
    store.save(result, learned)
    return result
