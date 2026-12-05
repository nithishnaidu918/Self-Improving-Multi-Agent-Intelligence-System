# Evo

Evo is a single-user workspace for evidence-backed decision briefs. Give it a goal and source notes. Inspect the plan, evidence, draft, critic checks, revisions and retrieved experience for each run.

## Try it locally

From this directory, using Python 3.11 or newer:

```powershell
python -m pip install "fastapi>=0.115,<1" "pydantic>=2.9,<3" "httpx>=0.27,<1" "uvicorn>=0.30,<1"
python -m uvicorn evo.api:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765 and select **Load example**, then **Run workflow**. Expand the attempts in **Agent trajectory**. Select **Use this goal again** and run with experience enabled. Compare the first-attempt scores and evidence tools. Disable experience for a cold comparison. Use **Benchmarks** to repeat the comparison on held-out goals in isolated databases.

The example uses fictional competitor briefs and simulated interview notes. For your own case, replace the goal and evidence notes. Local template mode runs offline. It demonstrates tool selection, revision and recall, and offers a tailored example for the meeting-assistant case. Choose model mode for open-ended strategy synthesis.

## Use a language model

Set the following environment variables before starting the API, or put them in a local `.env` file for Docker Compose. Supply a service that accepts OpenAI-style chat completions. The URL is the API base including any required version segment. The planner and execution agent require valid structured JSON responses.

```powershell
$env:EVO_MODEL_URL = "http://localhost:11434/v1"
$env:EVO_MODEL_NAME = "your-installed-model"
# For providers that require a key, set EVO_MODEL_KEY in the server environment.
```

Choose **Language model** in the workbench. With Docker Desktop and a host-local model server, use `http://host.docker.internal:11434/v1` and ensure that the service accepts connections from the container. The selected provider receives the goal, relevant evidence and retrieved feedback. Research searches the supplied notes. The agents have two read-only tools and a ceiling of three attempts.

## Run the Docker stack

With Docker Desktop running:

```powershell
docker compose up --build -d
docker compose ps
```

Open http://localhost:3000. Next.js forwards same-origin API requests to FastAPI. Docker uses LangGraph, the MCP stdio transport and PostgreSQL with pgvector. The database volume persists across restarts. The published web port binds to localhost. To stop the services and keep the data, run `docker compose down`. This configuration is for a trusted single-user workspace. Public multi-user hosting would require identity and per-user data isolation.

## How experience changes execution

| Role | Responsibility |
| --- | --- |
| Coordinator | Routes state between agents, enforces attempt limits, selects the highest scoring draft and commits the run. |
| Memory | Retrieves related human priorities, unresolved failure records and previously successful repairs. |
| Planner | Assigns work to research, execution and critique. |
| Research | Selects a single-note lookup or a multi-note comparison using the current workflow policy. |
| Execution | Produces a recommendation, cited quotations and optional pilot, threshold and risk analysis. |
| Critic | Checks quote grounding, lexical relevance, evidence diversity, a numeric test threshold and risk detail. |
| Optimizer | Maps failed checks to concrete policy changes, then sends the run through planning again. |

A score of 100 passes all five structural checks. Quotes must match the supplied source exactly. At least two distinct note texts are required for evidence diversity. The rubric cannot establish source independence, market truth or strategic merit. Source titles and text are supplied by the user.

Each finished run stores all attempts and trace events. A verified repair records which failed check subsequently passed. Unresolved runs store retry priorities as failure records. One editable human review per run can prioritize coverage, experimentation or risk. Its free-text note is available to model-backed agents. Memory uses 256-dimensional hashed word vectors and cosine similarity. Both stores use the same representation. SQLite performs an exact scan and PostgreSQL uses pgvector cosine distance. Policies change the workflow across runs. Model weights stay fixed.

Trace events include a task ID, agent, sequence, attempt and elapsed time. Typed plans, delegated tasks and result artifacts implement A2A-style handoffs inside one service. There is no external A2A network endpoint. The MCP server can also be launched separately with `python -m evo.mcp_server` after installing `requirements.txt`.

## Verify

```powershell
python -m unittest discover -s tests -v
python -m evo.benchmark
```

The benchmark seeds experience on one goal and evaluates a differently worded goal with memory enabled and disabled. It reports first-attempt score, attempt count and expected evidence coverage. It also checks that a case with missing evidence goes to human review. All records from the suite live in temporary databases. To run the benchmark on the Docker orchestration and tool transport, use `docker compose exec api python -m evo.benchmark`.

The portable server uses `evo-data/evo.sqlite`. Its workbench is the same interface served by Next.js in Docker. API documentation is available at `/docs` on the FastAPI server.
