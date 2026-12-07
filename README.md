# Evo | Self-Improving Multi-Agent Workflow Studio

Evo is a single-user application built around a question: **can an agent team use a mistake from one task to do better on the next?** Give it a goal, inspect what each agent did, and compare the next run against the first. Evo can produce a decision brief tied to evidence, an annotated paper list, an interactive meeting-room frontend, or a model-written answer.

In the included startup example, the first draft cited only one source and scored **45/100**. The critic identified three gaps. The optimizer changed the research tool and the drafting instructions. The revised brief scored **100/100**. When Evo retrieved those repairs on a later run, it passed on the first attempt. The changes live in workflow memory. The underlying language model keeps the same weights.


## Four worked examples

### 1. Generate a frontend you can open

**Ask:** “Build a video meeting room frontend”

In the workbench, leave **Deliverable** on **Choose from my goal** and select **Run workflow**. Evo recognizes the request, loads its bundled meeting-room template, checks the HTML, and returns a preview and a **Download HTML** button. The measured run returned `meeting-room.html`, scored **100/100**, and finished in one attempt.

Open the file locally. Switch from gallery to speaker view, open **Chat** and send a message, show the participant list, then leave and rejoin. Microphone and camera buttons change local UI state. The file is a self-contained prototype with simulated participants. A live call would require device capture, signaling and media transport.

**Can Evo build or upgrade my own project?** The runnable frontend it ships today is this meeting-room template. For another application, the written-answer workflow can draft code or suggest changes using the context you supply. Applying changes to a repository, executing its tests, and deploying a multi-file project are outside the current toolset.

### 2. Research a topic and inspect the sources

**Ask:** “Find 3 papers about AI agents since 2023”

To reproduce these exact results, set `$env:EVO_PAPER_LIVE = "0"` in the server terminal before starting portable Evo. The research agent extracts a count of three and a lower year bound of 2023. It searches the bundled nine-paper index, and the workbench displays the records, annotations and links. In the measured run the provenance was **Verified offline index**. All four bibliography checks passed on the first attempt.

| Returned paper | Authors and year as shown | Source record |
| --- | --- | --- |
| Toolformer: Language Models Can Teach Themselves to Use Tools | Schick et al., 2023 | [arXiv 2302.04761](https://arxiv.org/abs/2302.04761) |
| Reflexion: Language Agents with Verbal Reinforcement Learning | Shinn et al., 2023 | [arXiv 2303.11366](https://arxiv.org/abs/2303.11366) |
| Voyager: An Open-Ended Embodied Agent with Large Language Models | Wang et al., 2023 | [arXiv 2305.16291](https://arxiv.org/abs/2305.16291) |

Select **Download reading list** for the Markdown version. With live lookup enabled, Evo also queries arXiv, merges records by identifier, filters years, and returns up to 20 items. A request for the *latest* papers requires successful live coverage to pass. The links let you check the original work. The critic checks record structure and provenance cues, so judging a paper's findings still requires reading it.

### 3. Make a decision and trace a claim to its evidence

**Ask:** “Compare AI meeting assistants and propose a launch strategy for a small startup.”

Select **Load example** to use the three supplied notes about Fieldnote, RelayScribe, and discovery interviews. These competitors and interviews are fictional. With **Offline brief**, two attempts and memory retrieval off, the following happened:

| Step | Observed result |
| --- | --- |
| Research and first draft | `search_sources` returned one note. Its quotation and relevance passed. Evidence coverage, experiment and risk failed. Score **45/100**. |
| Repair | The planner switched to `compare_sources`. Execution used three notes, added a two-week pilot, a decision threshold and a sampling risk. Score **100/100**. |
| Recommendation | Pilot an action-item assistant with five operations teams. Continue if at least 80% of extracted tasks match human notes and at least two teams commit to a paid pilot. |
| Next run | With the same goal and memory enabled, Evo retrieved the earlier repairs and scored **100/100** on attempt one. |

**What counts as evidence here?** One finding cites source 3, which says “Three pilot teams said they would test a meeting assistant if it could demonstrate accurate action items in a two-week trial.” Open **Results**, find the quotation under **Evidence**, and compare it with the original note. The API also returns the one-based source number. The five-team pilot and 80% threshold are proposals to test. The three interviews do not establish demand or market size. The offline example uses authored proposal logic, including a branch for these fixture notes. A passing score alone does not demonstrate independent strategic reasoning.

### 4. Ask for a written technical answer

**Try with a chat model configured:** “Define precision at five, recall at five and mean reciprocal rank. Calculate each for a ranked list with relevant items at positions 2 and 4, assuming four relevant items exist.”

Choose **Model-written response**. The planner assigns the definitions and calculations, Research prepares observations and assumptions, Execution writes the answer, and the critic checks fulfillment and specificity. The Results page exposes the research handoff and review alongside the downloadable Markdown. A reader can check the worked example against precision@5 = 2/5, recall@5 = 2/4 and reciprocal rank = 1/2. With a single query, mean reciprocal rank is also 1/2. These values are a reference for checking your run. The automated evaluation below uses test providers for this workflow.

## Technical stack

| Layer | Portable runtime | Docker Compose runtime |
| --- | --- | --- |
| Browser UI | HTML, CSS and JavaScript served directly by FastAPI | Next.js 16 and React 19 on Node.js 22 load the same workbench assets and proxy API requests |
| API and validation | Python, FastAPI, Uvicorn and Pydantic v2. HTTPX handles outbound HTTP. Tested locally on Python 3.11.9. | Same API in a Python 3.12 container |
| Agent orchestration | Python coordinator with explicit state, roles and retry rules | LangGraph 1.x runs the same nodes and routing rules |
| Tools and agent communication | Shared Python tools by default, optional MCP over HTTP or stdio. A2A over HTTP delegates a whole goal. | MCP Python SDK over stdio by default. HTTP MCP and A2A are accessible through the frontend proxy. |
| Experience storage | SQLite and application-side cosine similarity | PostgreSQL 16, pgvector and psycopg 3 |
| Language model | Installed Ollama chat model or a configured chat-completions provider for model-backed work | API connects to a reachable model provider. Compose defines database, API and studio services. |
| Evaluation and observability | Weighted checks, model-based answer review, Python unittest suite, paired benchmark, live events and persisted per-attempt traces | Same evaluators, workbench and trace format |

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
3. Select **Use this goal again**, turn **Use past experience** on, and run it again. Inspect **Experience** to see the retrieved actions and their similarity to this goal. Compare the first attempts to see whether Evo used the repair immediately.

## How the agents work together

The seven roles share one run state. Their handoffs contain assignments, research results, drafts and checks. A role can be a deterministic function or a structured model call. Model-backed roles can use the same chat model.

```mermaid
flowchart TD
    A[Coordinator selects deliverable] --> B[Memory retrieves lessons]
    B --> C[Planner assigns work]
    C --> D[Research gathers evidence]
    D --> E[Execution builds deliverable]
    E --> F[Critic scores attempt]
    F -->|Repair available| G[Optimizer selects changes]
    G --> C
    F -->|Pass or stop| H[Coordinator selects best attempt]
    H --> I[Store run and lessons]
```

| Role | Implementation decision |
| --- | --- |
| Coordinator | An explicit deliverable wins. Automatic routing checks for paper requests, then meeting frontend requests. Other goals with notes or local mode become briefs. Remaining open-ended goals become written answers. |
| Memory | Retrieves related lessons for the selected deliverable and passes their actions to the planner. |
| Planner | Assigns tasks to Research, Execution and Critic. Model plans are schema-validated and missing role assignments are filled in. For a revision, the planner can receive the previous review. |
| Research | Ranks user notes by shared terms and preserves their source numbers. Paper requests search bibliography records. Written answers receive a packet of observations, assumptions and missing evidence. |
| Execution | Builds the selected artifact or brief. The model writer receives assignments, the research packet, retrieved feedback and any previous attempt. |
| Critic | Scores the actual output using the rubric for its type. A written answer receives a separate model review against the goal and assigned acceptance tasks. |
| Optimizer | Maps failed checks to actions such as widening source coverage, adding a measurable pilot, or asking for a specific revision. The next attempt starts at the planner. |

The default budget is two attempts, configurable from one to three. A score of 100 ends the run. A missing input or an unavailable critic can also end it early. Paper search can broaden once if live lookup is available. The coordinator keeps the highest-scoring attempt, with the later attempt winning a tie.

### What gets learned and persisted

Each saved run contains the goal, sources, selected output, attempts, rubric checks, score, elapsed times and handoffs. A separate lessons table records three kinds of experience:

| Origin | When Evo writes it | How a later run uses it |
| --- | --- | --- |
| Critic repair | A first-attempt failure passes on the selected attempt after the matching repair action was used | Starts with the action that previously worked |
| Unresolved failure | A selected attempt still fails a check with a known repair policy | Gives a related run a chance to address the gap earlier |
| Human feedback | A reviewer selects coverage, experiment or risk and optionally adds a note | Supplies that priority and note to later related tasks. Updating feedback replaces the prior human entry for that run. |

Retrieval hashes goal words into 256 dimensions, normalizes the vector and compares cosine similarity. It returns up to six lessons of the same output type at similarity **0.30 or higher**. This lexical method can miss paraphrases with different vocabulary. **Use past experience** controls retrieval for the current run. Evo still saves its outcome and lessons. The **Experience** panel shows retrieved and newly learned actions. The API includes the originating run ID for each retrieved lesson.

### Reading an outcome

| Status | Meaning |
| --- | --- |
| `accepted` | A brief, bibliography or meeting artifact passed all checks for its type. |
| `draft` | A model-written answer passed its review and is ready for human judgment. |
| `needs_review` | Checks remain unresolved or the answer critic was unavailable. When a writer finished before a critic outage, the draft is preserved. |

## Model and runtime configuration

Portable mode serves the browser UI directly from FastAPI, uses the Python coordinator, and stores runs in `evo-data/evo.sqlite`. Model discovery checks local Ollama chat models. If Ollama and model files are installed, Evo can start a loopback service on port 11438 when the standard service is unavailable. To select an installed tag, set `$env:EVO_LOCAL_MODEL` before starting the server.

For a chat-completions provider, set **both** `EVO_MODEL_URL` and `EVO_MODEL_NAME` in the server environment. Use the provider's API base URL, including its version prefix, and its exact model identifier. Set `EVO_MODEL_KEY` if it requires authentication. The provider must return the structured JSON requested for each role. Model requests can include the goal, supplied evidence and retrieved feedback. To keep paper searches within the bundled index in portable mode, set `$env:EVO_PAPER_LIVE = "0"`.

### Docker Compose

With Docker Desktop running, start the stack from the project root.

```powershell
docker compose up --build -d
docker compose ps
```

Open [the Docker workbench](http://localhost:3000). Compose runs the Next.js frontend, FastAPI, LangGraph, MCP tools over stdio, and PostgreSQL with pgvector. The published port binds to loopback for local, single-user access. For a model hosted on the Windows machine, configure the Compose API service with a reachable base URL such as `http://host.docker.internal:11434/v1` and an installed model name. The Compose file reads the provider settings from the shell or project `.env`. Run `docker compose down` to stop the services and retain the named database volume.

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

Portable runs call the tool implementations directly by default. To see MCP calls in a workbench or A2A run, start the API with the following settings. The client discovers and calls tools on the configured Evo endpoint. Open **Results**, then **Agent trajectory** and **Event log** to see the calling agent, tool and transport. Docker uses the SDK's stdio transport by default.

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

## API and configuration reference

### Workbench HTTP API

| Method and path | Purpose |
| --- | --- |
| `GET /api/config` | Read the configured engine, detected model and sample task. |
| `POST /api/runs` | Run a task synchronously and return the saved result (HTTP 201). |
| `POST /api/workflow-stream` | Submit the same task and receive newline-delimited JSON agent events, heartbeats and the final result or error. |
| `GET /api/runs` | List the newest 50 saved runs. |
| `GET /api/runs/{run_id}` | Retrieve sources, attempts, scores, trace, memory, feedback and deliverable. |
| `PUT /api/runs/{run_id}/feedback` | Save a priority of `coverage`, `experiment` or `risk`, plus an optional note of up to 500 characters. |
| `POST /api/benchmarks` | Run the isolated paired evaluation and return per-case results and control status. |

A task requires a `goal` of 12–2,000 characters. Supply up to 20 `sources`, each with a `title` of 1–160 characters and `text` of 12–6,000. Optional fields are `output` (`auto`, `brief`, `papers`, `meeting`, `answer`), `mode` (`auto`, `local`, `model`), `use_memory` (default `true`) and `max_attempts` (1–3, default 2). Both selectors default to `auto`. Unknown task fields are rejected. A brief's evidence and recommendation live under `report`. Frontends, paper lists and written answers also supply a typed `artifact`.

To inspect the same sample the UI uses, start the portable server and run this in a second PowerShell window:

```powershell
$base = "http://127.0.0.1:8765"
$task = (Invoke-RestMethod "$base/api/config").sample
$task.use_memory = $false
$run = Invoke-RestMethod -Method Post -Uri "$base/api/runs" -ContentType "application/json" -Body ($task | ConvertTo-Json -Depth 8)
$run.attempts | Select-Object number, tool, score
$run.report.findings | Format-Table source, quote -Wrap
```

### Environment settings

| Setting | Purpose |
| --- | --- |
| `EVO_ENGINE` | `portable` (default) or `langgraph`. LangGraph requires the full Python dependencies. |
| `DATABASE_URL` | SQLite file path or PostgreSQL connection URL. Default is `evo-data/evo.sqlite` relative to the launch directory. |
| `EVO_TOOL_TRANSPORT`, `EVO_MCP_URL` | Select `direct`, `mcp` (SDK stdio) or `mcp-http`. Set the endpoint URL for the HTTP client. |
| `EVO_AGENT_BASE_URL` | Override the client-facing base URL advertised in the A2A card, for example behind the Compose proxy. |
| `EVO_PAPER_LIVE` | Defaults to live arXiv lookup when there are search terms. Set to `0` for a reproducible offline bibliography. |
| `EVO_LOCAL_MODEL`, `OLLAMA_MODELS` | Select an installed local chat tag and, optionally, the Ollama model directory used for discovery. |
| `EVO_MODEL_URL`, `EVO_MODEL_NAME`, `EVO_MODEL_KEY` | Configure a chat-completions base URL, model name and optional bearer key for model-backed tasks. |
| `EVO_DB_PASSWORD` | Supplies the Compose database password on initial setup and the matching API connection string. |

For optional LangGraph, MCP SDK and PostgreSQL support in a Python environment, install the repository's full dependency list with `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Set portable variables in the shell that starts Uvicorn. For Compose, the supplied file forwards the model provider settings and configures the engine, database and tool transport in the API container.

## Tests and benchmark

**Evaluated on 7 December 2026** using Windows, Python 3.11.9, the portable engine and SQLite. All **19 automated tests passed**. Separate requests to the FastAPI application reproduced the frontend, paper list and decision-brief examples above. The paper example used the offline index. The figures below measure the bounded local brief workflow.

### How Evo assigns a score

Each passed check contributes its full weight. Failed checks contribute zero. Each deliverable has a different rubric.

| Decision-brief check | Points | What the implementation verifies |
| --- | ---: | --- |
| Grounding | 30 | At least one finding exists and every quotation occurs verbatim in the numbered source. |
| Relevance | 15 | At least one valid citation shares a subject term with the goal through its title or quoted text. |
| Coverage | 20 | Valid quotations refer to at least two distinct note texts. Duplicating a note under a different title does not improve coverage. |
| Experiment | 20 | The experiment field is populated and the decision rule contains a digit. |
| Risk | 15 | The risk field contains at least eight words. |

| Other deliverable | Scoring method |
| --- | --- |
| Paper list | Count and live coverage when “latest” is requested (40), canonical arXiv link format (30), title/authors/year present (20), unique identifiers (10). Year constraints are applied during retrieval. |
| Meeting frontend | Four static HTML checks worth 25 each look for a standalone document, required controls, chat input/handler markers, and responsive-layout markers. A browser interaction or real media call is outside this score. |
| Written answer | A separate model call judges whether the draft fulfills the request (60) and contains concrete details (40). A failed review can supply revision instructions for the next attempt. |

### How the memory comparison works

For each case the benchmark seeds a temporary database with a related goal, then evaluates a **differently worded goal using the same source notes**. The cold run disables retrieval. The warm run uses a separately seeded temporary database so it cannot learn from the cold comparison. Both get the same attempt budget. The harness checks that the warm first score increases, the warm final result is accepted, and the returned quotations contain both expected evidence strings. A separate missing-evidence control must finish as `needs_review`.

| Held-out goal | Cold first score | Warm first score | Attempts, cold → warm | Lessons retrieved | Both expected evidence strings present in warm output |
| --- | ---: | ---: | --- | ---: | --- |
| Choose a pilot segment for an AI meeting assistant | 45/100 | 100/100 | 2 → 1 | 1 | Yes |
| Compare documentation search pilot options for support teams | 45/100 | 100/100 | 2 → 1 | 1 | Yes |
| Design a course feedback experiment for instructors | 45/100 | 100/100 | 2 → 1 | 1 | Yes |

All three warm runs passed on the first attempt. The missing-evidence control returned **needs_review**. Across these fixtures, retrieval eliminated three revision attempts. This is evidence that Evo reused the measured repair policies on similar tasks. The sample is small and simulated. General-purpose model accuracy, research completeness, browser usability, latency improvements and real business outcomes would each need a separate evaluation.

### What the automated suite covers

| Suite | Tests | Coverage |
| --- | ---: | --- |
| [Workflow tests](tests/test_workflow.py) | 14 | Citation checks, negative controls, memory and feedback persistence, isolated benchmarks, request bounds, paper constraints, live event traces, structured model handoffs, revisions and critic outages |
| [Protocol tests](tests/test_protocols.py) | 5 | Discovery and errors, duplicate A2A submissions, persisted task retrieval, MCP tool calls and validation, and a delegated A2A task that uses MCP over real loopback HTTP |

The model-path tests use controlled provider responses to check orchestration and failure handling. This evaluation did not benchmark a live LLM, query live arXiv, start the Docker stack or exercise the optional SDK stdio connection.

Run the same checks from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m evo.benchmark
```

You can also select **Benchmarks** in the workbench and choose **Run benchmark**. With the Compose stack running, use `docker compose exec api python -m evo.benchmark` to run the paired benchmark with LangGraph and stdio MCP. Benchmark runs use temporary databases and leave your saved workbench history untouched.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `No module named uvicorn` | Run the portable install command under **Run locally on Windows**. Confirm with `.\.venv\Scripts\python.exe -m pip show uvicorn` and launch the server with that same interpreter. |
| The page opens but the answer is generic or empty | Open **Results** and inspect the selected deliverable, per-attempt draft and failed checks. A local brief needs relevant source notes. Use **Model-written response** and a configured chat model for open-ended requests. **Load example** gives you a known input to compare against. |
| Model request fails | Check the configured model name and base URL, provider access, and the server error. Model roles require structured JSON. An explicit model endpoint must include the provider's API base path. |
| Too few papers, or a request for recent work needs review | Check the displayed provenance, year and requested count. The offline index has nine records across several topics. Live arXiv availability and the 20-record cap affect coverage. |
| Memory retrieved nothing | Check **Use past experience**, the output type and goal similarity. A prior run needs a stored repair, actionable failure or reviewer preference to contribute a lesson. |
| The live display disconnects | Check **History** for a completed run. The UI stream and the stored run are separate. |

## Repository guide

| Location | Contents |
| --- | --- |
| [evo/contracts.py](evo/contracts.py) | Validated task, source, feedback, plan and brief schemas, plus the fictional startup example |
| [evo/workflow.py](evo/workflow.py) | Shared state, agent handoffs, retry routing, best-attempt selection and events for both engines |
| [evo/agents.py](evo/agents.py) and [evo/provider.py](evo/provider.py) | Planning, brief drafting and scoring, repair policies, model discovery and structured calls |
| [evo/research.py](evo/research.py) and [evo/papers.py](evo/papers.py) | Source ranking, offline bibliography, optional live arXiv lookup and date/count handling |
| [evo/deliverables.py](evo/deliverables.py) and [meeting.html](evo/templates/meeting.html) | Output routing, special-purpose artifact checks and the downloadable meeting frontend |
| [evo/storage.py](evo/storage.py) | SQLite and PostgreSQL persistence, feedback and lexical experience retrieval |
| [evo/api.py](evo/api.py) and [evo/a2a.py](evo/a2a.py) | Workbench API, task delegation and agent discovery |
| [evo/toolkit.py](evo/toolkit.py), [mcp_server.py](evo/mcp_server.py), [mcp_http.py](evo/mcp_http.py), [mcp_client.py](evo/mcp_client.py) and [rpc.py](evo/rpc.py) | Shared tool implementations, stdio server, HTTP server/client and JSON-RPC helpers |
| [web/public](web/public) and [web/app](web/app) | Shared workbench UI, downloads and live progress, plus the Next.js shell |
| [evo/benchmark.py](evo/benchmark.py) and [tests](tests) | Paired evaluation fixtures, negative control and regression suites |
| [requirements.txt](requirements.txt), [web/package.json](web/package.json) and [compose.yaml](compose.yaml) | Python and JavaScript dependencies and the three-service deployment |
