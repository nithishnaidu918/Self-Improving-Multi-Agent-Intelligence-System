import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from evo.agents import ProviderError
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

    @app.get("/api/config")
    def config():
        return {"model_available": bool(os.getenv("EVO_MODEL_URL") and os.getenv("EVO_MODEL_NAME")),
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
