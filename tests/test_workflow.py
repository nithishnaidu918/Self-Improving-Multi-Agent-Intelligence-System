import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from evo.agents import evaluate
from evo.api import create_app
from evo.benchmark import benchmark
from evo.contracts import SAMPLE, Task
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
        with patch.dict(os.environ, {"EVO_MODEL_URL":"","EVO_MODEL_NAME":""}):
            self.assertEqual(self.client.post("/api/runs", json={**SAMPLE.model_dump(),"mode":"model"}).status_code, 502)
        self.assertEqual(self.client.get("/api/runs").json(), [])

    def test_request_limits(self):
        self.assertEqual(self.client.post("/api/runs", json={"goal": "ab"}).status_code, 422)
        self.assertEqual(self.client.post("/api/runs", json={**SAMPLE.model_dump(), "max_attempts":4}).status_code,422)
        self.assertEqual(self.client.get("/api/runs/missing").status_code,404)

    def test_benchmark_never_writes_user_memory(self):
        self.assertTrue(self.client.post("/api/benchmarks").json()["passed"])
        self.assertEqual(self.client.get("/api/runs").json(), [])


if __name__ == "__main__":
    unittest.main()
