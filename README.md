# Evo | Self-Improving Multi-Agent Workflow Studio

Evo is a single-user application where a team of agents plans a task, produces a deliverable, evaluates it, and saves what helped. For example, if a competitive analysis relies on one source, the critic can flag the gap. The optimizer can switch the researcher to a multi-source comparison, and the memory agent can retrieve that repair the next time a similar analysis comes in. The workflow changes through experience. The model weights stay fixed.

## What you can ask Evo to do

| Example goal | What you get | What it needs |
| --- | --- | --- |
| “Compare these two meeting assistants and propose a launch strategy.” | A decision brief with quotations tied to your evidence notes, a recommendation, and checks for a pilot, a decision threshold and risk. | Paste source notes or select **Load example**. The built-in example runs offline. |
| “Find papers about LLMs, attention and AI agents.” | An annotated reading list with authors, years and arXiv links. Download it as Markdown. Evo can apply count and year constraints and returns up to 20 papers. | A nine-paper starter index works offline. Live arXiv search can extend it. Results show which source was available. |
| “Create a frontend of Zoom.” | A downloadable HTML prototype built from the included meeting-room template. Try chat, participant lists, gallery and speaker views, and leave/rejoin. Audio and video controls simulate local state. | Runs offline in the browser. |
| “Define precision at five, recall at five and mean reciprocal rank.” | A written answer with a conclusion and sections, a research handoff, and a critic review. Download the answer as Markdown. | An installed Ollama chat model or a configured chat-completions provider. |

**Can Evo build and upgrade a software project?** It can draft a project plan or code in a written response and revise that response after critique. Its executable frontend deliverable is the built-in meeting-room prototype. Reading an existing repository, applying multi-file changes, running that project's tests, and deploying upgrades are outside the current implementation. Run history stores outputs and feedback for future tasks.

## Run locally on Windows

Use PowerShell in the folder containing this README. Python 3.11 is the tested local interpreter. On a fresh checkout, create the virtual environment and install the four packages needed for portable mode. If you already have `.venv`, skip the first line.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "fastapi>=0.115,<1" "pydantic>=2.9,<3" "httpx>=0.27,<1" "uvicorn>=0.30,<1"
```

Start Evo with the **same interpreter**. Using the explicit path also resolves the common case where `uvicorn` was installed for a different Python installation.

```powershell
.\.venv\Scripts\python.exe -m uvicorn evo.api:app --host 127.0.0.1 --port 8765
```

Leave the terminal open and visit [Evo Workflow Studio](http://127.0.0.1:8765). Press `Ctrl+C` in that terminal to stop the server.

### See a repair carry into the next run

1. Select **Load example** to fill in the fictional competitor briefs. Turn **Use past experience** off, keep the attempt limit at **2**, and select **Run workflow**.
2. In **Results**, expand **Agent trajectory**. Compare the first draft's evidence tool and failed checks with the revised draft. Turning off memory skips retrieval for that run. Evo still records the run and its successful repairs.
3. Select **Use this goal again**, turn **Use past experience** on, and run it again. Inspect **Experience** to see which earlier run supplied the lesson. Compare the first attempts to see whether Evo used the repair immediately.

## How the agents work together

| Role | Handoff or decision |
| --- | --- |
| Coordinator | Routes the goal to a supported output type, enforces the attempt limit and saves the highest-scoring attempt. Later attempts win ties. |
| Memory | Retrieves lessons from similar goals with the same output type, including successful repairs, recorded failures and human feedback. |
| Planner | Assigns work to Research, Execution and Critic. For a written answer, it gives the critic specific acceptance tasks. |
| Research | Looks up supplied evidence, searches paper records, or prepares observations, assumptions and evidence gaps for the writer. |
| Execution | Produces the selected deliverable from the assignments and research handoff. |
| Critic | Evaluates the actual output. Decision briefs use evidence and structure checks. Written responses receive a separate model review for fulfillment and specificity. |
| Optimizer | Maps failed checks to a repair, such as comparing more sources. When a retry is available, the planner receives the feedback for the next attempt. |

A run defaults to two attempts and supports one to three. The workbench streams the active agent and attempt. Expand a finished attempt to see its plan, draft and checks. Model-written answers also expose the research packet and critic feedback. Model-backed roles can share a single model.

**Reading an outcome.** `accepted` means the selected deliverable passed its workflow's checks. A passing model-written response is labeled `draft` for human review. `needs_review` means one or more checks failed or the critic was unavailable, for example when required evidence is missing. If the writing agent finishes but the model critic is unavailable, Evo keeps the draft for review.

## Model and runtime configuration

Portable mode serves the browser UI directly from FastAPI, uses the Python coordinator, and stores runs in `evo-data/evo.sqlite`. Model discovery checks local Ollama chat models. If Ollama and model files are installed, Evo can start a loopback service on port 11438 when the standard service is unavailable. To select an installed tag, set `$env:EVO_LOCAL_MODEL` before starting the server.

For a chat-completions provider, set **both** `EVO_MODEL_URL` and `EVO_MODEL_NAME` in the server environment. Use the provider's API base URL, including its version prefix, and its exact model identifier. Set `EVO_MODEL_KEY` if it requires authentication. The provider must return the structured JSON requested for each role. Model requests can include the goal, supplied evidence and retrieved feedback. To keep paper searches within the bundled index in portable mode, set `$env:EVO_PAPER_LIVE = "0"`.

### Docker Compose

With Docker Desktop running, start the stack from the project root.

```powershell
docker compose up --build -d
docker compose ps
```

Open [the Docker workbench](http://localhost:3000). Compose runs the Next.js frontend, FastAPI, LangGraph, MCP source-lookup tools over stdio, and PostgreSQL with pgvector. The published port binds to loopback for local, single-user access. For a model hosted on the Windows machine, configure the Compose API service with a reachable base URL such as `http://host.docker.internal:11434/v1` and an installed model name. The Compose file reads the provider settings from the shell or project `.env`. Run `docker compose down` to stop the services and retain the named database volume.

Both runtimes use the same workflow nodes. The seven internal roles pass plans, assignments and results through shared workflow state. External agents can delegate to the coordinator over A2A. Both memory stores compare 256-dimensional hashed word vectors using cosine similarity. The portable server also provides [interactive API documentation](http://127.0.0.1:8765/docs).

## Connect a tool client or another agent

| Interface | Address on the portable server | What the caller receives |
| --- | --- | --- |
| MCP tool server | `POST /api/mcp` | Discovery and results for individual research and evaluation tools |
| A2A agent card | `GET /.well-known/agent-card.json` | Evo's skills, supported media types and JSON-RPC address |
| A2A coordinator | `POST /api/a2a` | A completed task with its deliverable, Evo outcome, score and attempt count |

### MCP tools

Connect a Streamable HTTP MCP client to `http://127.0.0.1:8765/api/mcp`. The endpoint implements stateless JSON responses for protocol version `2025-06-18`. Clients initialize, send the initialized notification, discover tools with `tools/list` and invoke them with `tools/call`. The stdio server is also available through `python -m evo.mcp_server` with the MCP SDK installed. Paper lookup can contact arXiv when live search is enabled.

| Tool | Input | Result |
| --- | --- | --- |
| `search_sources` | Goal and numbered-by-position source notes | Closest evidence note with its original source number |
| `compare_sources` | Goal and source notes | Up to four ranked notes with stable source numbers |
| `search_papers` | Goal and optional `broaden` flag | Paper records, source links, search constraints and provenance |
| `evaluate_brief` | Goal, source notes and structured decision brief | Five rubric checks with weights and pass/fail results |

Portable runs call the tool implementations directly by default. To see MCP calls in a workbench or A2A run, start the API with the following settings. The client discovers and calls tools on the configured Evo endpoint. Open **Results → Agent trajectory → Event log** to see the calling agent, tool and transport. Docker uses the SDK's stdio transport by default.

```powershell
$env:EVO_TOOL_TRANSPORT = "mcp-http"
$env:EVO_MCP_URL = "http://127.0.0.1:8765/api/mcp"
.\.venv\Scripts\python.exe -m uvicorn evo.api:app --host 127.0.0.1 --port 8765
```

### Delegate a task with A2A

Evo exposes a single-turn, synchronous subset of the A2A 1.0 JSON-RPC binding. `SendMessage` accepts text, or a JSON data part using the same task fields as `POST /api/runs`. `GetTask` retrieves a saved result by task ID, including after a restart. A client can reuse a context ID to group submissions. Replaying the same message ID and task returns the saved run. A changed goal needs a new message ID.

With the server running, try this in a second PowerShell window. The meeting template runs without a model.

```powershell
$card = Invoke-RestMethod "http://127.0.0.1:8765/.well-known/agent-card.json"
$endpoint = $card.supportedInterfaces[0].url
$message = @{
    messageId = [guid]::NewGuid().ToString()
    role = "ROLE_USER"
    parts = @(@{ text = "Create a frontend of Zoom" })
}
$send = @{ jsonrpc = "2.0"; id = 1; method = "SendMessage"; params = @{ message = $message } }
$reply = Invoke-RestMethod -Method Post -Uri $endpoint -ContentType "application/json" -Body ($send | ConvertTo-Json -Depth 10)
$reply.result.task.metadata
$get = @{ jsonrpc = "2.0"; id = 2; method = "GetTask"; params = @{ id = $reply.result.task.id } }
Invoke-RestMethod -Method Post -Uri $endpoint -ContentType "application/json" -Body ($get | ConvertTo-Json -Depth 5)
```

The A2A state `TASK_STATE_COMPLETED` means the workflow finished. Inspect `metadata.evoOutcome` to distinguish an accepted result, a draft, and work that needs review. These runs appear in **History** and can supply repairs for later workbench or delegated tasks. The workbench's live event stream is a separate Evo API. The A2A card advertises synchronous operation with streaming and push notifications disabled. All endpoints share the trusted single-user workspace.

Read the protocol specifications for the wire formats. [A2A specification](https://a2a-protocol.org/latest/specification/) · [MCP transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)

## Tests and benchmark

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m evo.benchmark
```

The benchmark seeds experience on one goal, then evaluates a differently worded goal with and without retrieval. It uses temporary databases. The three simulated cases cover meeting assistants, documentation search and course feedback.

| Result on each of the three held-out goals | Memory off | Memory on |
| --- | ---: | ---: |
| First-attempt rubric score | 45/100 | 100/100 |
| Attempts to pass | 2 | 1 |

The missing-evidence control returned `needs_review`. The rubric awards points for exact quotations, lexical relevance, distinct evidence notes, a numerical experiment threshold and risk detail. Strategic quality and factual accuracy still require judgment. The automated suite exercises model handoffs and failure handling with test providers. To run the benchmark through the Compose orchestration and MCP transport, use `docker compose exec api python -m evo.benchmark`.
