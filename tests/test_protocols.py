import json
import os
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx
import uvicorn

from evo.api import create_app
from evo.contracts import SAMPLE


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = str(Path(temp.name) / "protocol.db")
        env = patch.dict(os.environ, {"EVO_TOOL_TRANSPORT":"direct","EVO_PAPER_LIVE":"0","EVO_ENGINE":"portable"})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(create_app(self.path))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def rpc(self, path, method, params, **kwargs):
        return self.client.post(path,json={"jsonrpc":"2.0","id":7,"method":method,"params":params},**kwargs).json()

    def send(self, message_id, task):
        return self.rpc("/api/a2a","SendMessage",{"message":{"messageId":message_id,"contextId":"research-session",
            "role":"ROLE_USER","parts":[{"data":task,"mediaType":"application/json"}]}})

    def test_delegation_retries_persistence_and_learning(self):
        card = self.client.get("/.well-known/agent-card.json").json()
        self.assertEqual(card["supportedInterfaces"][0]["protocolVersion"],"1.0")
        self.assertEqual(card["supportedInterfaces"][0]["url"],"http://testserver/api/a2a")
        task = SAMPLE.model_dump()
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _:self.send("first",task),range(2)))
        cold = replies[0]["result"]["task"]
        self.assertEqual(cold,replies[1]["result"]["task"])
        self.assertEqual(len(self.client.get("/api/runs").json()),1)
        self.assertEqual(cold["metadata"]["attempts"],2)
        self.assertEqual(cold["contextId"],"research-session")
        self.assertEqual(self.send("first",{**task,"goal":"An entirely different request."})["error"]["code"],-32602)
        with TestClient(create_app(self.path)) as reopened:
            result = reopened.post("/api/a2a",json={"jsonrpc":"2.0","id":1,"method":"GetTask","params":{"id":cold["id"]}}).json()
            self.assertEqual(result["result"],cold)
        warm = self.send("second",task)["result"]["task"]
        self.assertEqual(warm["metadata"]["attempts"],1)
        run = self.client.get("/api/runs/"+warm["id"]).json()
        self.assertEqual(run["memory"][0]["run_id"],cold["id"])
        self.assertEqual(warm["artifacts"][0]["parts"][1]["data"],run["report"])

    def test_text_task_and_protocol_errors(self):
        message = {"messageId":"meeting","role":"ROLE_USER","parts":[{"text":"Create a frontend of Zoom"}]}
        task = self.rpc("/api/a2a","SendMessage",{"message":message,"configuration":{
            "acceptedOutputModes":["application/json"]}})["result"]["task"]
        part, = task["artifacts"][0]["parts"]
        self.assertEqual(part["data"]["kind"],"meeting")
        self.assertEqual(self.rpc("/api/a2a","GetTask",{"id":"absent"})["error"]["code"],-32001)
        self.assertEqual(self.rpc("/api/a2a","SendMessage",{"message":message,"configuration":{
            "returnImmediately":True}})["error"]["code"],-32004)
        self.assertEqual(self.rpc("/api/a2a","GetTask",{},headers={"A2A-Version":"0.3"})["error"]["code"],-32009)
        self.assertEqual(self.rpc("/api/a2a","Unknown",{})["error"]["code"],-32601)

    def test_mcp_discovery_and_tools(self):
        init = self.rpc("/api/mcp","initialize",{"protocolVersion":"2025-06-18",
            "clientInfo":{"name":"test","version":"1"},"capabilities":{}})
        self.assertIn("tools",init["result"]["capabilities"])
        notification = self.client.post("/api/mcp",json={"jsonrpc":"2.0","method":"notifications/initialized"})
        self.assertEqual(notification.status_code,202)
        names = {tool["name"] for tool in self.rpc("/api/mcp","tools/list",{})["result"]["tools"]}
        self.assertEqual(names,{"search_sources","compare_sources","evaluate_brief","search_papers"})
        task = SAMPLE.model_dump()
        args = {"goal":task["goal"],"sources":task["sources"]}
        def call(name,arguments):
            result = self.rpc("/api/mcp","tools/call",{"name":name,"arguments":arguments})["result"]
            self.assertFalse(result["isError"])
            return json.loads(result["content"][0]["text"])
        self.assertEqual(len(call("search_sources",args)),1)
        self.assertEqual(len(call("compare_sources",args)),3)
        run = self.client.post("/api/runs",json=task).json()
        self.assertEqual(call("evaluate_brief",{**args,"report":run["report"]}),run["attempts"][-1]["checks"])
        self.assertTrue(call("search_papers",{"goal":"Find papers on LLM agents"})["papers"])

    def test_mcp_rejects_bad_input_and_untrusted_browser_origin(self):
        bad = self.rpc("/api/mcp","tools/call",{"name":"compare_sources","arguments":{}})
        self.assertTrue(bad["result"]["isError"])
        unknown = self.rpc("/api/mcp","tools/call",{"name":"unknown"})
        self.assertEqual(unknown["error"]["code"],-32602)
        response = self.client.post("/api/mcp",headers={"Origin":"https://other.invalid"},
                                    json={"jsonrpc":"2.0","id":1,"method":"tools/list"})
        self.assertEqual(response.status_code,403)

    def test_delegated_workflow_uses_mcp_over_loopback(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            base = f"http://127.0.0.1:{sock.getsockname()[1]}"
            env = {"EVO_TOOL_TRANSPORT":"mcp-http","EVO_MCP_URL":base+"/api/mcp","EVO_AGENT_BASE_URL":base}
            with patch.dict(os.environ,env), httpx.Client(trust_env=False,timeout=30) as client:
                server = uvicorn.Server(uvicorn.Config(create_app(self.path),log_level="error",ws="none"))
                thread = threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
                thread.start()
                try:
                    for _ in range(100):
                        if server.started:
                            break
                        time.sleep(.05)
                    self.assertTrue(server.started)
                    url = client.get(base+"/.well-known/agent-card.json").json()["supportedInterfaces"][0]["url"]
                    def delegate(message_id, task):
                        params = {"message":{"messageId":message_id,"role":"ROLE_USER","parts":[{"data":task}]}}
                        reply = client.post(url,json={"jsonrpc":"2.0","id":1,"method":"SendMessage","params":params}).json()
                        self.assertIn("result",reply,reply)
                        task_id = reply["result"]["task"]["id"]
                        return client.get(base+"/api/runs/"+task_id).json()
                    cold = delegate("cold",SAMPLE.model_dump())
                    warm = delegate("warm",SAMPLE.model_dump())
                    self.assertEqual([len(cold["attempts"]),len(warm["attempts"])],[2,1])
                    events = [e for e in cold["trace"] if e.get("transport")=="mcp-http"]
                    self.assertEqual([e["tool"] for e in events],["search_sources","evaluate_brief","compare_sources","evaluate_brief"])
                    papers = delegate("reading",{"goal":"Find 2 papers about LLM agents","output":"papers"})
                    self.assertEqual(len(papers["artifact"]["papers"]),2)
                    self.assertTrue(any(e.get("tool")=="search_papers" and e.get("transport")=="mcp-http" for e in papers["trace"]))
                finally:
                    server.should_exit = True
                    thread.join(10)
