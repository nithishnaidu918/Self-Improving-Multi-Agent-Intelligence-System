import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from evo.agents import evaluate
from evo.api import create_app
import httpx
from evo.contracts import SAMPLE
from evo.storage import Store


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "evo.db")
        self.env = patch.dict(os.environ, {"EVO_ENGINE": "portable", "EVO_TOOL_TRANSPORT": "direct"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(create_app(self.path))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def run_case(self, task=SAMPLE, **changes):
        response = self.client.post("/api/runs", json={**task.model_dump(), **changes})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_recall_repairs_and_persistence(self):
        cold = self.run_case()
        warm = self.run_case()
        self.assertEqual([a["score"] for a in cold["attempts"]], [45,100])
        self.assertEqual([a["tool"] for a in cold["attempts"]], ["search_sources","compare_sources"])
        self.assertEqual(warm["memory"][0]["run_id"], cold["id"])
        self.assertEqual(len(warm["attempts"]), 1)
        self.assertEqual(Store(self.path).get(warm["id"])["score"], 100)
        self.assertEqual(self.run_case(use_memory=False)["attempts"][0]["score"], 45)

    def test_negative_controls(self):
        for sources in ([], [SAMPLE.sources[0].model_dump()] * 2):
            run = self.run_case(sources=sources)
            self.assertEqual(run["status"], "needs_review")
            self.assertIn("coverage", run["unresolved"])
        self.assertEqual(Store(self.path).recall("botanical orchid pollination"), [])

    def test_citation_verification(self):
        report = self.run_case()["report"]
        report["findings"][0]["quote"] = "Unsupported quotation"
        checks = {c["key"]: c["passed"] for c in evaluate(SAMPLE, report)}
        self.assertFalse(checks["grounding"])

    def test_human_feedback_and_failure_memories(self):
        run = self.run_case(max_attempts=1)
        self.assertEqual(run["status"], "needs_review")
        path = "/api/runs/" + run["id"] + "/feedback"
        for action in ["risk", "experiment"]:
            self.assertEqual(self.client.put(path, json={"priority": action, "note": "Check pilot retention."}).status_code, 200)
        with TestClient(create_app(self.path)) as reopened:
            self.assertEqual(reopened.get(path[:-9]).json()["feedback"]["priority"], "experiment")
        warm = self.run_case()
        by_origin = {m["origin"]:m for m in warm["memory"]}
        self.assertEqual(by_origin["human"]["actions"], ["experiment"])
        self.assertIn("coverage", by_origin["failure"]["actions"])

    def test_model_contract_and_error_atomicity(self):
        from evo.provider import ProviderError
        with patch.dict(os.environ, {"EVO_MODEL_URL":"","EVO_MODEL_NAME":""}), patch("evo.provider.chat", side_effect=ProviderError("Model unavailable")):
            self.assertEqual(self.client.post("/api/runs", json={**SAMPLE.model_dump(),"mode":"model"}).status_code, 502)
        self.assertEqual(self.client.get("/api/runs").json(), [])

    def test_model_adapter_passes_plan_and_critic_feedback(self):
        contexts = []
        def completions(url, *, json:dict, **kwargs):
            from json import dumps, loads
            messages = json["messages"]
            context = loads(messages[1]["content"])
            contexts.append(context)
            if "planner" in messages[0]["content"]:
                output = {"steps": [{"owner":"Research", "task":"Compare the supplied company briefs."}]}
            else:
                output = {"recommendation":"Pilot a meeting assistant with operations teams.",
                          "findings":[{"source": row["id"], "quote": row["text"]} for row in context["evidence"]],
                          "experiment":"Run a two-week test.", "decision_rule":"Expand if 4 of 5 teams renew.",
                          "risk":"Interviews can overrepresent early adopters. Validate with a second segment."}
            return httpx.Response(200, request=httpx.Request("POST",url),
                                  json={"choices":[{"message":{"content":dumps(output)}}]})
        with patch.dict(os.environ, {"EVO_MODEL_URL":"http://test.invalid/v1","EVO_MODEL_NAME":"fixture"}), \
                patch("evo.agents.httpx.post", side_effect=completions):
            run = self.run_case(mode="model")
        self.assertEqual(run["status"], "accepted")
        self.assertEqual(contexts[-1]["previous_attempt"]["score"], 80)
        self.assertEqual(contexts[-1]["plan"][0]["owner"], "Research")

    def test_request_limits(self):
        self.assertEqual(self.client.post("/api/runs", json={"goal": "ab"}).status_code, 422)
        self.assertEqual(self.client.post("/api/runs", json={**SAMPLE.model_dump(), "max_attempts":4}).status_code,422)
        self.assertEqual(self.client.get("/api/runs/missing").status_code,404)

    def test_saved_user_goals_without_notes(self):
        with patch("evo.papers.search_live", side_effect=httpx.ConnectError("offline")):
            papers = self.run_case(goal="collect all paparsabout llm like attention is all you need and ai agnets",
                                  sources=[], mode="auto")
        records = papers["artifact"]["papers"]
        self.assertEqual(len(records),len({p["url"] for p in records}))
        self.assertTrue({"1706.03762","2210.03629","2303.11366"} <= {p["id"] for p in records})
        self.assertIn("offline",papers["artifact"]["origin"])
        room = self.run_case(goal="create a frontend of zoom", sources=[], mode="auto")
        self.assertEqual(room["artifact"]["kind"],"meeting")
        self.assertIn('id="openChat"',room["artifact"]["html"])
        self.assertEqual(self.client.get("/api/runs/"+room["id"]).json()["artifact"],room["artifact"])

    def test_unknown_paper_topic_does_not_substitute_ai_papers(self):
        with patch("evo.papers.search_live", return_value=[]):
            result = self.run_case(goal="Find papers about orchid pollination",sources=[],mode="auto")
        self.assertEqual(result["artifact"]["papers"],[])
        self.assertEqual(result["status"],"needs_review")

    def test_open_goal_revises_after_semantic_feedback(self):
        from evo import agents
        calls = []
        def respond(role, instructions, context, schema):
            calls.append((role,context))
            if role == "planner":
                return {"steps":[{"owner":"Research","task":"Identify ranked retrieval metrics."},
                                 {"owner":"Execution","task":"Define recall using the ranked set."},
                                 {"owner":"Critic","task":"Check the metric definition."}]}
            if role == "research agent":
                self.assertIn("Identify ranked retrieval metrics.",context["assignments"])
                return {"observations":["Recall requires a relevance set."],"assumptions":[],"missing_evidence":[]}
            if role == "critic":
                self.assertIn("Check the metric definition.", context["acceptance_tasks"])
                good = sum(role=="critic" for role,_ in calls) > 1
                return {"fulfills_request":good,"concrete_details":good,"revision":"Include a metric for each retrieval stage."}
            self.assertIn("Recall requires a relevance set.", context["research_packet"]["observations"])
            return {"conclusion":"Measure retrieval quality on a held-out query set.",
                    "sections":[{"heading":"Recall","content":"Count retrieved relevant documents and divide by all relevant documents."}]}
        with patch.object(agents,"model_request",side_effect=respond):
            r = self.run_case(mode="auto",sources=[],goal="Explain how to measure retrieval quality.")
        self.assertEqual(r["status"],"draft")
        self.assertEqual(r["learned"],["fulfillment","specificity"])
        writers = [c for role,c in calls if role=="writing agent"]
        self.assertIn("retrieval stage", writers[1]["previous_attempt"]["review"])
        self.assertIn("retrieval stage", Store(self.path).recall(r["goal"],"answer")[0]["note"])
        self.assertEqual(Store(self.path).recall(r["goal"],"papers"),[])
        self.assertEqual({e["agent"] for e in r["trace"]},{"Coordinator","Memory","Planner","Research","Execution","Critic","Optimizer"})

    def test_live_agent_events_match_persisted_trace(self):
        response = self.client.post("/api/workflow-stream",json=SAMPLE.model_dump())
        import json
        messages = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(messages[-1]["type"],"result")
        run = messages[-1]["run"]
        events = [m["event"] for m in messages if m["type"]=="agent"]
        self.assertTrue(any(e.get("phase")=="started" for e in events))
        self.assertEqual([e for e in events if "phase" not in e],run["trace"])
        self.assertEqual(self.client.get("/api/runs/"+run["id"]).json()["trace"],run["trace"])

    def test_paper_count_and_date_are_enforced(self):
        with patch("evo.papers.search_live",side_effect=httpx.ConnectError("offline")):
            result = self.run_case(goal="Find 5 papers on LLM agents after 2024",mode="auto",sources=[])
            self.assertEqual(result["status"],"needs_review")
            self.assertEqual(result["artifact"]["papers"],[])
            self.assertIn("specified 5",result["report"]["recommendation"])
            result = self.run_case(goal="Find 2 papers on agents in 2023",mode="auto",sources=[])
            self.assertEqual(len(result["artifact"]["papers"]),2)
            self.assertTrue(all(p["year"]==2023 for p in result["artifact"]["papers"]))

    def test_critic_outage_preserves_draft_without_learning_false_failure(self):
        from evo.provider import ProviderError
        def respond(role, instructions, context, schema):
            if role == "planner":
                return {"steps":[{"owner":"Research","task":"Identify the evaluation metric."}]}
            if role == "research agent":
                return {"observations":[],"assumptions":[],"missing_evidence":[]}
            if role == "critic":
                raise ProviderError("Model unavailable")
            return {"conclusion":"Measure recall on labeled items.", "sections":[
                {"heading":"Recall","content":"Divide the count of retrieved relevant items by the count of all relevant items."}]}
        with patch("evo.agents.model_request",side_effect=respond):
            r = self.run_case(goal="Explain how to measure retrieval quality.",mode="auto",sources=[])
        self.assertEqual(r["status"],"needs_review")
        self.assertEqual(r["unresolved"],["review_unavailable"])
        self.assertTrue(r["artifact"]["answer"])
        self.assertEqual(Store(self.path).recall(r["goal"],"answer"),[])

    def test_benchmark_never_writes_user_memory(self):
        self.assertTrue(self.client.post("/api/benchmarks").json()["passed"])
        self.assertEqual(self.client.get("/api/runs").json(), [])


if __name__ == "__main__":
    unittest.main()
