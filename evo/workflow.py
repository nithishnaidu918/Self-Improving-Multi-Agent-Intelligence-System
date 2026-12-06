"""Two execution engines share the same nodes, routes and trace contract."""
import os
import time
from datetime import datetime, timezone
from typing import TypedDict
from uuid import uuid4

from evo import agents, deliverables, papers
from evo.contracts import Task


class State(TypedDict, total=False):
    task: Task
    memories: list
    actions: list
    plan: list
    evidence: list
    tool: str
    report: dict
    artifact: dict
    assignments: dict
    research_notes: dict
    paper_constraints: dict
    attempts: list
    trace: list


def run_task(task, store, engine=None, on_event=None, *, delegation=None):
    run_id = delegation["task_id"] if delegation else str(uuid4())
    created = datetime.now(timezone.utc).isoformat()
    engine = engine or os.getenv("EVO_ENGINE", "portable")
    kind = deliverables.kind(task)
    if task.mode == "auto" and kind == "brief":
        task = task.model_copy(update={"mode": "model" if agents.provider.available() else "local"})

    def event(name, detail, attempt, sequence, elapsed=0):
        return {"agent":name,"detail":detail,"attempt":attempt,"sequence":sequence,
                "task_id":run_id,"elapsed_ms":round(elapsed,2)}

    opened = event("Coordinator", f"Assigned a {kind} workflow with a budget of {task.max_attempts} attempts.", 1, 1)
    initial = State(task=task, trace=[opened], attempts=[])
    if on_event:
        on_event(opened)

    def memory(s):
        memories = store.recall(task.goal, kind) if task.use_memory else []
        actions = sorted({a for m in memories for a in m["actions"]})
        return {"memories": memories, "actions": actions}, f"Retrieved {len(memories)} related experiences."

    def planner(s):
        prior = s["attempts"][-1] if s["attempts"] else {}
        if kind in {"brief", "answer"}:
            steps = agents.plan(task, s["actions"], s["memories"], open_ended=kind=="answer", revision=prior.get("review",""))
        else:
            steps = deliverables.plan(kind, task.goal)
        assignments = {role:[step["task"] for step in steps if step["owner"]==role] for role in ("Research","Execution","Critic")}
        tool = {"papers":"paper_search","meeting":"meeting_ui","answer":"research_notes"}.get(kind)
        if kind == "brief":
            tool = "compare_sources" if "coverage" in s["actions"] else "search_sources"
        updates = {"plan":steps, "assignments":assignments,"tool":tool}
        if kind == "papers":
            updates["paper_constraints"] = papers.assignment(task.goal)
            if "matches" in s["actions"]:
                updates["tool"] = "broader_paper_search"
        return updates, f"Delegated {len(steps)} tasks. Research tool: {updates['tool']}."

    def research(s):
        if kind == "papers":
            catalog = agents.call_tool("search_papers", {"goal":task.goal,"broaden":s["tool"]=="broader_paper_search"})
            return {"artifact":catalog}, f"Retrieved {len(catalog['papers'])} papers. {catalog['origin']}."
        if kind == "meeting":
            return {"evidence":[]}, "Selected the self-contained meeting room and its supported controls."
        if kind == "answer":
            evidence = agents.lookup(task,"compare_sources",s["assignments"]["Research"]) if task.sources else []
            notes = agents.model_request("research agent", "Carry out the assigned investigation. Separate observations from assumptions. "
                "Use citations only for supplied numbered evidence. When no external evidence was provided, label empirical claims as "
                "assumptions or missing evidence. Give concrete technical facts or design alternatives that help the writer answer the goal.",
                {"goal":task.goal,"assignments":s["assignments"]["Research"],"evidence":evidence},deliverables.ResearchNotes)
            return {"evidence":evidence,"research_notes":notes}, f"Passed {len(notes['observations'])} observations and {len(notes['missing_evidence'])} evidence gaps to Execution."
        tool = s["tool"]
        evidence = agents.lookup(task, tool, s["assignments"]["Research"])
        return {"evidence": evidence, "tool": tool}, f"{tool} returned {len(evidence)} notes."

    def execution(s):
        prior = s["attempts"][-1] if s["attempts"] else None
        if kind == "meeting":
            artifact = deliverables.meeting()
            return {"artifact":artifact,"report":deliverables.brief("Open the interactive meeting-room prototype or download its standalone HTML.")}, "Built the meeting-room frontend."
        if kind == "papers":
            catalog = s["artifact"]
            count = len(catalog["papers"])
            summary = (f"Found {count} matching papers. This is a bounded reading list." if count else
                       "No matching records were found. Try a topic or paper title, or retry with live arXiv access.")
            requested = s["paper_constraints"]["count"]
            if requested and count < requested:
                summary += f" The request specified {requested}; this run returned {count}."
            return {"report":deliverables.brief(summary)}, summary
        if kind == "answer":
            response = agents.model_request("writing agent","Deliver the requested work itself. Start with a direct conclusion. Use the sections for the actual content. "
                "If asked for a numbered collection, provide one distinct section per item up to ten. A section must explain its subject, not promise to explain it. "
                "Use the constraints and evidence provided. "
                "Give concrete details, distinguish assumptions from sourced observations, and do not invent citations. "
                "For a strategy, address alternatives, positioning, distribution, validation and risks. For code, supply usable code.",
                {"goal":task.goal,"notes":s["evidence"],"retrieved_feedback":s["memories"],"policies":s["actions"],
                 "assignments":s["assignments"]["Execution"], "research_packet":s["research_notes"],
                 "plan":s["plan"],"previous_attempt":prior}, deliverables.WrittenAnswer)
            text = "\n\n".join([response["conclusion"], *(s["heading"]+"\n"+s["content"] for s in response["sections"])])
            return {"artifact":{"kind":"answer","answer":text},"report":deliverables.brief(text)}, "Wrote a goal-specific response."
        report = agents.draft(task, s["evidence"], s["actions"], s["plan"], s["memories"], prior)
        return {"report": report}, f"Produced a brief with {len(report['findings'])} findings."

    def critic(s):
        review_unavailable = False
        if kind == "brief":
            checks = agents.call_tool("evaluate_brief", {"goal":task.goal,"sources":[v.model_dump() for v in task.sources],
                                                        "report":s["report"]})
        elif kind == "answer":
            try:
                review = agents.model_request("critic","Compare the actual answer with every requested output. Mark fulfillment false if an item or constraint is missing. "
                    "Mark concrete_details false for generic boilerplate, invented sources, or a promise to do the work later. "
                    "Explain any required revision with a specific missing item.",
                    {"goal":task.goal,"acceptance_tasks":s["assignments"]["Critic"],"research_packet":s["research_notes"],
                     "answer":s["artifact"]["answer"],"evidence":s["evidence"]},deliverables.AnswerReview)
                checks = [dict(key="fulfillment", passed=review["fulfills_request"],weight=60,
                               criterion="The response delivers the requested items and constraints."),
                          dict(key="specificity",passed=review["concrete_details"],weight=40,
                               criterion="The response includes details specific to the requested work.")]
            except agents.ProviderError:
                review_unavailable = True
                review = {"revision":"The critic was unavailable. The written draft is saved for human review."}
                checks = [dict(key="review_unavailable",passed=False,weight=100,criterion=review["revision"])]
        else:
            checks = [dict(key=k,passed=ok,weight=w,criterion=c) for k,ok,w,c in deliverables.checks(s["artifact"],task.goal)]
        score = sum(c["weight"] for c in checks if c["passed"])
        attempt = {"number": len(s["attempts"])+1, "tool": s["tool"], "actions": s["actions"],
                   "report": s["report"], "checks": checks, "score": score, "plan": s["plan"]}
        if kind == "papers":
            attempt["artifact"] = s["artifact"]
        if kind == "answer":
            attempt["artifact"] = s["artifact"]
            attempt["review"] = review["revision"]
            attempt["research_notes"] = s["research_notes"]
            attempt["review_unavailable"] = review_unavailable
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
        if (last["score"] == 100 or last.get("review_unavailable") or len(s["attempts"]) >= task.max_attempts
                or kind == "meeting" or (kind == "brief" and not task.sources)):
            return "end"
        if kind == "papers" and (not s["artifact"]["live_available"] or s["tool"]=="broader_paper_search"):
            return "end"
        return "optimizer"

    roles = {"memory": ("Memory", memory), "planner": ("Planner", planner), "research": ("Research", research),
             "execution": ("Execution", execution), "critic": ("Critic", critic), "optimizer": ("Optimizer", optimizer)}

    def traced(name, fn):
        def invoke(s):
            start = time.perf_counter()
            number = len(s["attempts"]) + (0 if name == "Optimizer" else 1)
            if on_event:
                on_event({**event(name, "Working", number, len(s["trace"])+1), "phase":"started"})
            updates, detail = fn(s)
            finished = event(name,detail,number,len(s["trace"])+1,1000*(time.perf_counter()-start))
            finished["received_from"] = s["trace"][-1]["agent"]
            tool_name = None
            if name == "Research":
                if kind == "papers":
                    tool_name = "search_papers"
                elif kind == "brief":
                    tool_name = s["tool"]
                elif kind == "answer" and task.sources:
                    tool_name = "compare_sources"
            elif name == "Critic" and kind == "brief":
                tool_name = "evaluate_brief"
            if tool_name:
                finished["tool"] = tool_name
                finished["transport"] = os.getenv("EVO_TOOL_TRANSPORT","direct")
            if on_event:
                on_event(finished)
            return {**updates, "trace": [*s["trace"], finished]}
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
              "output":kind, "artifact":best.get("artifact",state.get("artifact")),
              "sources": [s.model_dump() for s in task.sources], "status": "accepted" if best["score"] == 100 else "needs_review",
              "score": best["score"], "selected_attempt": best["number"], "report": best["report"],
              "attempts": attempts, "trace": state["trace"], "memory": state["memories"], "learned": learned,
              "unresolved": [c["key"] for c in best["checks"] if not c["passed"]],
              "feedback": None}
    if kind == "answer" and result["status"] == "accepted":
        result["status"] = "draft"
    final = event("Coordinator",f"Selected attempt {best['number']} with status {result['status']}.",
                  best["number"],len(result["trace"])+1)
    final["received_from"] = "Critic"
    result["trace"].append(final)
    if delegation:
        result["delegation"] = delegation
    if store.save(result, learned) is False:
        return store.get(run_id)
    if on_event:
        on_event(final)
    return result
