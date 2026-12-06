import os
import json
import logging
from queue import Empty, Queue
from threading import Thread
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from evo.agents import ProviderError
from evo import a2a, mcp_http, provider
from evo.benchmark import benchmark
from evo.contracts import SAMPLE, Feedback, Task
from evo.storage import Store
from evo.workflow import run_task

ASSETS = Path(__file__).resolve().parent.parent / "web" / "public"


def create_app(target=None):
    @asynccontextmanager
    async def lifespan(application):
        application.state.store = Store(target)
        yield

    app = FastAPI(title="Evo", version="1.0", lifespan=lifespan)
    app.include_router(a2a.router)
    app.include_router(mcp_http.router)

    @app.get("/api/config")
    def config():
        name = provider.available()
        return {"model_available": bool(name), "model_name": name,
                "engine": os.getenv("EVO_ENGINE", "portable"), "sample": SAMPLE}

    @app.get("/api/runs")
    def history():
        return app.state.store.history()

    @app.get("/api/runs/{run_id}")
    def detail(run_id: str):
        try:
            return app.state.store.get(run_id)
        except KeyError:
            raise HTTPException(404, "Run not found.")

    @app.post("/api/runs", status_code=201)
    def run(task: Task):
        try:
            return run_task(task, app.state.store)
        except ProviderError as exc:
            raise HTTPException(502, str(exc))

    @app.post("/api/workflow-stream")
    def stream(task: Task):
        events = Queue()

        def execute():
            try:
                result = run_task(task, app.state.store, on_event=lambda e: events.put({"type":"agent","event":e}))
                events.put({"type":"result","run":result})
            except ProviderError as exc:
                events.put({"type":"error","detail":str(exc)})
            except Exception:
                logging.getLogger(__name__).exception("Workflow could not finish")
                events.put({"type":"error","detail":"The workflow could not finish. See the server log for the failed operation."})

        def messages():
            Thread(target=execute,daemon=True).start()
            while True:
                try:
                    message = events.get(timeout=10)
                except Empty:
                    message = {"type":"heartbeat"}
                yield json.dumps(message) + "\n"
                if message["type"] in {"result","error"}:
                    return

        return StreamingResponse(messages(),media_type="application/x-ndjson",
                                 headers={"Cache-Control":"no-store","X-Accel-Buffering":"no"})

    @app.put("/api/runs/{run_id}/feedback")
    def feedback(run_id: str, data: Feedback):
        try:
            app.state.store.feedback(run_id, data)
        except KeyError:
            raise HTTPException(404, "Run not found.")
        return data

    @app.post("/api/benchmarks")
    def evaluate():
        return benchmark()

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home():
        return (ASSETS / "workbench.html").read_text(encoding="utf-8")

    app.mount("/studio", StaticFiles(directory=ASSETS / "studio"), name="studio")
    return app


app = create_app()
