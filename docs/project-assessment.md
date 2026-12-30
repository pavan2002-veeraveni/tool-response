# Topic 12 - Project Documentation and Evidence Report

This report describes the repository as inspected, not an intended future design. **Implemented** means present in the code and supported by tests or recorded evidence. **Partial** means a related fixture or subset exists but does not satisfy the full behavior implied by the assessment. **Missing** means no implementation was found. All model/tool examples in this report are deterministic local fixtures unless explicitly stated otherwise.

## 1. Project overview

Tool Response Engineering Lab is a small web application for demonstrating compact, typed observations returned from tools. Its intended users are learners completing the Topic 12 hands-on assessment, assessors, and engineers reviewing response shaping and error handling.

The application provides:

- A React dashboard for launching a fixed goal or guardrail scenario, selecting an observation budget, and inspecting the resulting tool envelope.
- A FastAPI service that validates run requests, dispatches deterministic local fixture lookups, shapes observations, and records run summaries and trace events in SQLite.
- A retry/timeout/error demonstration, a per-run successful-response cache, and a ten-goal raw-versus-shaped comparison.
- Docker Compose, GitHub Actions, a Vercel deployment, and generated JSON assessment evidence.

The core assessment topics are represented in executable code: the tool response envelope, deterministic budget estimates and truncation/summarization, three error categories, run-scoped caching, trace events, and an ablation over ten fixture goals. The application is **not** connected to an LLM or an external tool provider. Its planner selects from a hard-coded goal list; the guardrail sequence deliberately injects failure cases. Accordingly, the ablation measures a deterministic expected-substring rubric, not real agent success.

### Scope and assumptions

- **In scope:** reproducible local demonstrations of response shaping and policies, automated backend tests, trace/evidence generation, and a basic dashboard.
- **Assumption:** a deterministic fixture dataset makes the assessment runnable without credentials, network access, or external service availability.
- **Not assumed:** that fixture results prove production model behavior, real provider latency, model-token usage, or a deployable agent protocol.
- **Deployment constraint:** the live Vercel app uses SQLite on an ephemeral function filesystem. It is suitable for the demo, not durable production workloads.
- No formal project plan, ADR, or decision log is present. The implementation sequence and choices below are inferred from the source and existing docs; undocumented alternatives are not attributed to the project.

## 2. Requirements and acceptance criteria

| Requirement | Implementation and evidence | Status |
|---|---|---|
| Every tool result uses `{ok, data, error, meta}` | `ToolResponse` and `envelope()` in [`backend/app/core.py`](../backend/app/core.py); envelope tests and fixture-wide contract test in [`backend/tests/test_domain.py`](../backend/tests/test_domain.py). This contract applies to tool results, not every REST response. | **Implemented** |
| Compact observations respect a token budget | `token_count()` and `shape()` in `core.py`; scalar-field compaction or bounded preview; tests for truncation, summarization, and invalid budgets. The estimator is `ceil(UTF-8 bytes / 4)`, not a model tokenizer. | **Implemented, approximate** |
| Distinguish transient, fatal, and user-fixable errors | `ToolError` categories in `core.py`; simulated retry, timeout, fatal, and schema-failure paths in `Runner.call()` and `Runner.execute()` in [`backend/app/service.py`](../backend/app/service.py). | **Implemented for fixtures; generic tool exceptions are not handled** |
| Cache identical calls within a run and show cache hits | Canonical JSON/SHA-256 key includes run ID; successful results are cached on a `Runner`; `cache.hit`/`cache.miss` traces; test and repeated-call evidence. | **Implemented** |
| Compare raw and shaped results on ten goals | `run_ablation()` executes every fixed goal in both modes and scores each actual observation using an expected-substring check; saved output is [`evidence/assessment-demo.json`](../evidence/assessment-demo.json). | **Implemented as a fixture rubric, not a live-agent ablation** |
| Strict function schemas | Pydantic models validate tool names, required fields, field lengths, and reject extra fields. There is no provider-facing JSON Schema export, no explicit Pydantic `strict=True` setting, and no LLM function-calling integration. | **Partial** |
| Dispatch loop | `Runner` validates and calls a deterministic planner output. A standard run performs one tool call; the guardrails scenario walks a fixed sequential list. There is no general model/tool conversation loop. | **Partial** |
| Parallel tool calls | No parallel tool dispatcher was found. A test uses a thread pool to exercise concurrent SQLite trace writes; that is not parallel tool execution. | **Missing** |
| Recoverable errors and guardrails | Retry, timeout, fatal, invalid-planner-output, step-cap, and observation-budget behavior are exercised by local fixtures and tests. No general retry wrapper surrounds arbitrary tool functions or provider requests. | **Partial: fixture-only** |
| Input/output budget limits | HTTP request validation constrains `budget` to 4-2000 and `max_steps` to 1-12; output shaping truncates/summarizes and traces `budget.truncated`. There is no prompt/input token budget or dedicated `budget.rejected` trace event. | **Partial** |
| Validate model output before dispatch | `PlannedToolCall` and per-tool argument validation quarantine invalid planner output before dispatch. The planner is local and deterministic. | **Implemented for tool requests** |
| Validate final model output | There is no model-generated final answer. The observation field `validation: "valid"` is assigned by the shaper; it is not a final-output schema check. | **Missing** |
| Structured traces | SQLite trace events include an event name, run ID, timestamp, and redacted JSON payload. Model/planner, cache, tool, shaping, and step-cap events are recorded for the fixture flow. | **Implemented for local execution** |
| Tests and reproducible evidence | 16 backend tests; `backend/assessment_demo.py`; the saved JSON report; and a passing GitHub Actions run with an uploaded `assessment-evidence` artifact. | **Implemented** |
| Traceability for real model/tool calls | There are no external model calls or production tool calls to trace. | **Missing** |

### Submission deliverables

| Deliverable | Repository evidence | Status |
|---|---|---|
| Runnable source and documented commands | [`README.md`](../README.md), [`docs/execution.md`](execution.md), backend and frontend source | **Present** |
| Automated success and failure tests | [`backend/tests/test_domain.py`](../backend/tests/test_domain.py), 16 tests passed in the verification below | **Present** |
| Output/evidence for all five tasks | [`evidence/assessment-demo.json`](../evidence/assessment-demo.json), plus the Actions artifact linked in [the verified workflow run](https://github.com/pavan2002-veeraveni/tool-response/actions/runs/52712591125) | **Present, fixture-based** |
| README, system, implementation, execution, test, result, and deployment documentation | [`docs/README.md`](README.md) and linked docs; this report adds the cross-cutting audit | **Present** |
| Screenshots or recorded demo video | No screenshot/video asset was found in the repository. | **Pending** |

## 3. Planning and design

No separate planning document or ADR records an original design process. The implementation can be read as a sequence of assessment-sized components:

1. Define the envelope, error categories, redaction, cache identity, token estimate, and shaping primitive.
2. Add fixture goals, Pydantic argument validation, orchestration, simulated policy paths, caching, and SQLite trace persistence.
3. Expose runs, history, traces, and ablation through FastAPI.
4. Build a dashboard to start scenarios and inspect responses, measurements, and traces.
5. Add automated tests, a repeatable evidence generator, Docker packaging, CI/image publishing, and Vercel routing.

These are inferred from the current source organization and documentation, not a claim that a plan was written before implementation. The recorded constraints favor reproducibility and no-secret setup: the provider is a deterministic fixture, SQLite avoids an external database dependency, and token counts use an offline estimate. The repository documentation describes PostgreSQL and durable storage as future deployment work; neither is implemented. No comparative decision record for other frameworks, databases, or provider choices was found.

### System architecture

The following diagram reflects the deployed same-origin Vercel routes. Local Compose uses its Nginx frontend container as the `/api/` proxy instead of Vercel Services; local Vite development proxies `/api` directly to FastAPI.

```mermaid
flowchart LR
    U[Browser / assessor] --> V[Vercel Services routing]
    V -->|/| F[React + TypeScript + Vite frontend]
    V -->|/api/*| A[FastAPI REST API]
    F -->|same-origin JSON requests| A
    A --> R[RunRequest validation]
    R --> O[Runner / deterministic local planner]
    O --> P[PlannedToolCall + argument validation]
    P --> C[Runner-local successful-result cache]
    C --> T[Fixture lookups / simulated guardrail tools]
    T --> E[Typed envelope + redaction]
    E --> S[Observation shaping and token estimate]
    S --> D[(SQLite Store)]
    O -->|events and summaries| D
    D --> A
    A --> F
```

### Request workflow

```mermaid
sequenceDiagram
    participant User
    participant UI as React dashboard
    participant API as FastAPI
    participant Runner
    participant Fixture as Local fixture
    participant Store as SQLite Store
    User->>UI: Choose goal/scenario and budget
    UI->>API: POST /api/runs
    API->>API: Validate RunRequest and supported standard goal
    API->>Store: Create run ID
    API->>Runner: Execute deterministic plan
    Runner->>Runner: Validate planned tool name and arguments
    Runner->>Runner: Check run-scoped cache
    Runner->>Fixture: Lookup or simulate policy result
    Fixture-->>Runner: Envelope {ok, data, error, meta}
    Runner->>Runner: Redact and shape observation
    Runner->>Store: Persist trace events
    Runner-->>API: Run summary, calls, observation, traces
    API->>Store: Persist final run status and summary
    API-->>UI: JSON run result
    UI-->>User: Show response, metrics, and trace
```

The sequence shows the local fixture path, not an LLM protocol. The standard path is a single deterministic tool choice; the guardrail path is a hard-coded sequential demonstration, not an autonomous multi-hop loop.

## 4. Application architecture

### Frontend

- [`frontend/src/main.tsx`](../frontend/src/main.tsx) mounts the React application.
- [`frontend/src/ui.tsx`](../frontend/src/ui.tsx) contains the five dashboard views and fetches `/api/*`.
- [`frontend/src/style.css`](../frontend/src/style.css) defines the dashboard layout and responsive styles.
- [`frontend/vite.config.ts`](../frontend/vite.config.ts) proxies `/api` to local FastAPI during development.
- [`frontend/nginx.conf`](../frontend/nginx.conf) serves the built single-page application and proxies `/api/` in the container deployment.

### Backend and boundaries

- [`backend/app/main.py`](../backend/app/main.py) owns FastAPI routes, `RunRequest`, CORS configuration, route-level validation, and HTTP 404/422 responses.
- [`backend/app/core.py`](../backend/app/core.py) owns `ToolError`, `ToolResponse`, `envelope()`, key-name redaction, canonical cache identity, token estimation, and shaping.
- [`backend/app/service.py`](../backend/app/service.py) owns the fixed goal and fixture data, tool argument schemas, `Runner`, error simulation, in-memory cache, SQLite `Store`, trace writes, and ablation.
- [`backend/assessment_demo.py`](../backend/assessment_demo.py) runs the standard scenario, guardrail scenario, repeated-call cache demonstration, and ablation, then writes a JSON evidence report.

There is no separate domain/service package, ORM, external provider adapter, or model SDK. The local planner and tool fixtures live in `service.py`; the API does not accept a caller-provided function or arbitrary Python callable. The browser does not call SQLite directly. The API returns run records, tool calls, observations, and traces to the frontend.

### Runtime and deployment configuration

- [`docker-compose.yml`](../docker-compose.yml) runs a Python backend and an Nginx-served frontend, with configurable host ports and a named SQLite data volume.
- [`backend/Dockerfile`](../backend/Dockerfile) uses Python 3.12 slim and starts Uvicorn.
- [`frontend/Dockerfile`](../frontend/Dockerfile) builds the Vite UI with Node 22 and serves it with Nginx.
- [`vercel.json`](../vercel.json) routes `/api/*` to FastAPI and other paths to the Vite frontend.
- [`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml) runs backend tests/evidence generation and frontend build; on non-PR runs it publishes two GHCR images. Azure Container Apps deployment is an optional gated job, not the Vercel deployment mechanism.

The workflow runs on pushes to `main`/`master`, version tags, pull requests, and manual dispatch. Pull requests validate without publishing images. A `main` push can update an existing staging Container App only when `AZURE_DEPLOY_ENABLED` is `true`; manual dispatch offers staging or production. The workflow updates existing apps and does not provision infrastructure. Production approval depends on GitHub Environment configuration. The inspected Azure job was skipped, so neither Azure stage is claimed as deployed. Vercel is a separate CLI-managed deployment.

### Data flow

For a standard request, the API validates the body and goal, creates a run ID, and invokes `Runner`. `Runner` validates the local planner's selected call, checks its per-run cache, reads a fixture, constructs a tool envelope, shapes the observation, and persists trace events. The API then stores the completed summary and returns the run structure. The UI displays the returned response and events. The ablation endpoint runs ten fixed goals once in raw mode and once in shaped mode, stores each run and the aggregate report, then returns the measurements.

## 5. Data model and API

### Persistence model

SQLite DDL is created directly by `Store.__init__()` in `backend/app/service.py` using `CREATE TABLE IF NOT EXISTS`.

| Table | Columns | Purpose and relationships |
|---|---|---|
| `runs` | `id TEXT PRIMARY KEY`, `scenario TEXT`, `status TEXT`, `summary TEXT`, `created REAL` | Run identity, status, JSON-encoded summary, and Unix timestamp. |
| `traces` | `id INTEGER PRIMARY KEY`, `run_id TEXT`, `ts REAL`, `event TEXT`, `payload TEXT` | Ordered, run-correlated trace records. `payload` is JSON text and is redacted before insert. There is no declared foreign-key constraint. |
| `ablations` | `id TEXT PRIMARY KEY`, `created REAL`, `report TEXT` | JSON-encoded aggregate ablation report and creation timestamp. |

There are no ORM/database model classes, migration files, migration runner, schema version, or database migration command. Pydantic classes validate API/tool inputs; they do not define a separate ORM schema. On startup, the store creates missing tables in the configured SQLite file. The default local path is `./data/tool_response.db` relative to the process working directory; Compose sets `/data/tool_response.db` on a named volume; Vercel defaults to `/tmp/tool_response.db`.

### HTTP API

The API is mounted at the `/api` prefix. Run requests are limited by `RunRequest`: `scenario` is `standard` or `guardrails`, `goal` is at most 300 characters, `budget` is 4-2000, `max_steps` is 1-12, and extra fields are forbidden. Standard runs must use one of the ten published goals. The run API always invokes the shaped mode; raw mode is selected internally by the ablation.

| Method and route | Purpose | Request and response shape | Error behavior |
|---|---|---|---|
| `GET /api/health` | Readiness and runtime identity | No body; returns `status`, `database`, and `provider`. | No custom error mapping. |
| `GET /api/goals` | Return the fixed supported goal IDs and text | No body; JSON array of `{id, goal}`. | No custom error mapping. |
| `POST /api/runs` | Execute a standard or guardrails run | JSON `RunRequest`; returns `run_id`, `status`, `scenario`, `goal`, `summary`, `calls`, and `traces`. | 422 for invalid request or unsupported standard goal. |
| `GET /api/runs` | List recent runs | No body; JSON array, limited in the store to the latest 30; `summary` is decoded from JSON text. | No custom error mapping. |
| `GET /api/runs/{run_id}` | Get a run and correlated traces | Returns run columns, decoded `summary`, and `traces`. | 404 with `{"detail":"Run not found"}` when absent. |
| `GET /api/runs/{run_id}/traces` | Get traces for a run | JSON array of trace records. | 404 when the run is absent. |
| `POST /api/ablations` | Run the ten-goal raw/shaped comparison | No meaningful request fields; frontend sends `{}`; returns aggregate metrics and per-goal outcomes. | No custom tool/provider error mapping. |
| `GET /api/ablations/{ablation_id}` | Retrieve a saved report | Returns ablation ID/time plus decoded report fields. | 404 with `{"detail":"Ablation not found"}` when absent. |

Tool-result envelopes are nested in `calls[].response`. REST endpoints themselves generally return route-specific JSON rather than `{ok, data, error, meta}`. FastAPI's request-validation errors use its standard 422 response shape. In the guardrail scenario, `status: "completed"` means the demonstration plan finished or hit its configured stop; inspect `summary.success` separately to determine whether the goal succeeded. No authentication, authorization, rate limiting, or pagination parameters are implemented.

## 6. Function-calling implementation

### Registered names and argument schemas

The supported tool name is a Python `Literal` (`ToolName`) in `service.py`. The argument models are Pydantic `BaseModel` classes with `extra="forbid"`. All listed fields are required; the `EmptyArguments` model accepts no fields.

The table below is a direct summary of the Pydantic definitions. The repository does **not** contain an exported provider-ready JSON Schema document or a schema registry.

| Tool name | Argument object (JSON Schema summary) |
|---|---|
| `lookup_ticket` | Object, required `ticket_id: string`, `minLength: 1`, `maxLength: 32`, no extra properties. |
| `service_status` | Object, required `service: string`, `minLength: 1`, `maxLength: 64`, no extra properties. |
| `lookup_build` | Object, required `build_id: string`, `minLength: 1`, `maxLength: 32`, no extra properties. |
| `on_call` | Object, required `team: string`, `minLength: 1`, `maxLength: 64`, no extra properties. |
| `release_info` | Object, required `service: string`, `minLength: 1`, `maxLength: 64`, no extra properties. |
| `incident` | Object, required `incident_id: string`, `minLength: 1`, `maxLength: 32`, no extra properties. |
| `latency` | Object, required `region: string`, `minLength: 1`, `maxLength: 64`, no extra properties. |
| `deployment` | Object, required `deployment_id: string`, `minLength: 1`, `maxLength: 32`, no extra properties. |
| `simulate_transient` | Empty object; no properties and no extra properties. |
| `simulate_timeout` | Empty object; no properties and no extra properties. |
| `simulate_fatal` | Empty object; no properties and no extra properties. |

The `tool` discriminator's allowed values are exactly the eleven tool names above. Argument values do not have enums; fixture membership is checked at runtime. The class named `StrictArguments` sets `extra="forbid"` but does not set Pydantic's global strict mode. `PlannedToolCall.arguments` is initially a generic dictionary; `Runner._validate_model_output()` applies the tool-specific model before dispatch.

### Dispatch, messages, and errors

`Runner.execute()` builds a local planner candidate from the chosen `GOALS` entry. It validates that candidate as a `PlannedToolCall`, validates the argument model, and then calls `Runner.call()`. `Runner.call()` looks up a registered argument schema and fixture map; it does not use `eval`, dynamic imports, or caller-selected Python functions. Invalid planner output produces a quarantined `INVALID_MODEL_OUTPUT` tool-shaped error and does not dispatch. Unknown tool names passed through the planner fail the `Literal` validation; direct invalid calls are converted to `INVALID_ARGUMENT`. Missing fixture identifiers also return `INVALID_ARGUMENT`. Extra or malformed arguments fail Pydantic validation.

There is no provider-generated assistant message containing `tool_calls`, no `tool_call_id`, no message history, and no matching assistant/tool-role messages appended to a conversation. The candidate is a local Python dictionary; the resulting `calls` list and trace events are returned to the dashboard. Multiple model tool calls and parallel dispatch are therefore not implemented. The guardrail scenario processes a fixed list sequentially.

Tool results use the envelope with an optional typed error containing `code`, `category`, `message`, `retryable`, and optional `details`. Transient, fatal, and user-fixable are represented as categories. The simulated transient path retries; the simulated fatal path does not; validation failures are user-fixable and are not dispatched. The timeout fixture returns a transient-category error with `retryable: false`.

There is no general exception boundary around arbitrary tool code because the current tool set is fixture lookup plus explicit simulations. The application therefore has no demonstrated policy for converting arbitrary provider/tool exceptions into safe typed envelopes, nor a test proving traceback handling for such exceptions. The fixed error messages do not include Python tracebacks; that is not equivalent to a general traceback-leak prevention guarantee.

## 7. Reliability, security, and observability

| Control | Actual behavior | Boundary or gap |
|---|---|---|
| Per-call timeout | The `simulate_timeout` fixture waits up to 250 ms and traces `tool.timeout`. | Only the simulated operation uses a timeout; there is no remote request or general timeout wrapper. The underlying demonstration thread is a daemon and may finish later. |
| Retries/backoff | `simulate_transient` records two failures, waits 100 ms then 200 ms, and succeeds on the third attempt. The trace declares a maximum of three attempts. | Fixed fixture delays, not provider policy. `attempts: 2` records retries in this path, not the total of three tries. |
| Error actions | The transient fixture retries; fatal returns without retry; invalid planner/arguments are rejected; failed envelopes are not cached. | No generic exception classifier or live-provider behavior. |
| Step/hop cap | API accepts 1-12 steps; `Runner` caps its value at 12. The guardrail list is sequential and logs `agent.step_cap` when it stops early. | A standard goal executes one call, not a general iterative agent loop. |
| Output budget | Shaper redacts, estimates, summarizes scalar fields where possible, or emits a bounded preview. Over-budget output is marked `truncated` and traced as `budget.truncated`. | UTF-8 bytes divided by four is only a deterministic estimate. No tokenizer integration. |
| Budget rejection | Invalid API budget values are rejected by `RunRequest` with 422; direct `shape()` rejects invalid values with `ValueError`. | There is no dedicated `budget.rejected` event, prompt/input token budget, or provider context accounting. |
| Tool-request validation | Planner output is checked against `PlannedToolCall` and tool-specific Pydantic models before dispatch; invalid output is quarantined. | This validates tool requests, not a final natural-language answer or a provider response schema. |
| Secret handling | `redact()` recursively replaces values under keys matching credential-like names in envelopes and trace payloads. Runtime settings are environment-based; `.env.example` contains a blank `MODEL_API_KEY` placeholder. | No model key is consumed. Redaction is key-name-based, not a scan of arbitrary string contents. The included source scan found no hard-coded credential-like assignments. |
| Trace persistence | `Store.trace()` writes JSON payloads after key-based redaction, with run ID, timestamp, event, and payload. | No external tracing backend, model usage/cost fields, or retention policy. |
| Storage durability | Compose uses a named volume; local development uses a SQLite file. | Vercel uses `/tmp/tool_response.db`, which is ephemeral and not shared durably across instances/cold starts. |

Trace examples and full generated evidence are in [`evidence/assessment-demo.json`](../evidence/assessment-demo.json). The report contains a standard run, a guardrail run, a cache demonstration, and the ten-goal ablation. Relevant event names include `model.output`, `model.quarantine`, `cache.miss`, `cache.hit`, `tool.attempt`, `tool.retry`, `tool.timeout`, `tool.result`, `observation.shaped`, `budget.truncated`, and `agent.step_cap`. Trace payloads are persisted as JSON text; `id`, `run_id`, and `ts` are SQLite columns, with `event` as the event name.

For application commit `6feb56451899afc796e1f53bed38c435bda8d31b`, the inspected GitHub Actions run [52712591125](https://github.com/pavan2002-veeraveni/tool-response/actions/runs/52712591125) reports successful backend tests/evidence, frontend build, and both image-publication jobs. Its Azure deployment job was **skipped** because the deployment gate is not enabled. The Azure job requires external Azure resources, GitHub environment configuration, OIDC trust, and package-pull credentials; none is demonstrated as provisioned by this repository.

## 8. Frontend experience

The dashboard in `frontend/src/ui.tsx` provides:

1. **Overview:** latest run stats, scenario/goal selectors, budget slider, execution pipeline, latest response, and recent run history.
2. **Response inspector:** raw tool envelope beside the shaped observation, with budget, cache, validation marker, truncation state, and retry count.
3. **Guardrails:** navigation to the guardrail scenario and a policy reference; after a guardrail run, it lists the expected quarantine/retry/timeout/fatal/step-cap paths.
4. **Ablation:** starts the ten-goal comparison and displays raw/shaped success, token counts, and per-goal outcomes.
5. **Traces:** displays timestamps, event names, and payloads for the most recent in-memory UI run result.

On mount, the UI requests health, goals, and recent runs. The API health state distinguishes checking/connected/offline; the run button is disabled when the API is offline or a request is busy. Empty panels explain how to create a run. Request errors are displayed in a dismissible alert. Loading actions change button labels. Run results and trace payloads are rendered as JSON/text.

There are no frontend unit/component tests in the package scripts and no real screenshot or video asset in the repository. UI appearance and interaction are not claimed as pixel-verified by this report.

## 9. Setup and execution

### Prerequisites and environment

- Python 3.10+; the checked-in [`backend/.python-version`](../backend/.python-version) selects 3.12.
- Node.js 20+ and npm for documented local development; the CI and frontend image use Node 22.
- Docker Compose v2 is optional.
- No external model/tool API key is needed or consumed in fixture mode.

Runtime/environment settings:

| Name | Use and default |
|---|---|
| `DATABASE_PATH` | SQLite file path; defaults to `./data/tool_response.db`. Compose sets `/data/tool_response.db`; Vercel uses `/tmp/tool_response.db` when `VERCEL=1` and no override is given. |
| `FRONTEND_ORIGIN` | Single allowed CORS origin; defaults to `http://localhost:5173`, Compose sets `http://localhost:8080`. |
| `BACKEND_PORT` / `FRONTEND_PORT` | Optional host port overrides in Compose; defaults are 8000 and 8080. |
| `BACKEND_API_ORIGIN` | Frontend Nginx proxy destination; defaults to `http://backend:8000` in the frontend image. |
| `MODEL_API_KEY` | Blank optional-future placeholder in `.env.example`; current application code does not read it. |
| `VERCEL` | Vercel-provided platform variable used by the backend to select its writable `/tmp` SQLite path. |

CI deployment-only names are configured in GitHub, not required for local execution. The workflow expects the `AZURE_DEPLOY_ENABLED` repository variable plus Azure OIDC secrets (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`), GHCR pull credentials, and environment variables for existing Container Apps and origins. Do not copy secret values into this document or source code.

### Local development commands (PowerShell)

Backend, from the project root:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173`; Vite proxies `/api` to `http://localhost:8000`. FastAPI's interactive docs are at `http://localhost:8000/docs`.

### Database initialization

There is no migration command. Importing the service constructs `Store`, creates the parent directory, opens SQLite, and executes the three `CREATE TABLE IF NOT EXISTS` statements. Set `DATABASE_PATH` before starting the backend to select another file.

### Compose

From the project root:

```powershell
docker compose up --build
```

Open `http://localhost:8080`; API is exposed at `http://localhost:8000`. Compose persists local records in named volume `tool-data`. `docker compose down` stops containers but leaves the volume; `docker compose down -v` removes it.

### Tests, evidence, and frontend production build

From `backend/`:

```powershell
python -m pytest -q
python assessment_demo.py
```

When run from `backend/` as shown, the evidence script writes the report to the project-root `evidence/assessment-demo.json`. For a frontend production build, from `frontend/`:

```powershell
npm ci
npm run build
```

### Mock and real provider support

There is no model/provider adapter or API to inject mocked model responses. The fixed `GOALS` list acts as a deterministic local planner; the guardrails plan injects known malformed and failure cases. There is also no supported command for real provider mode. `MODEL_API_KEY` is a placeholder only, and the application does not read it. Connecting a real provider would require new implementation, schemas, secret handling, timeout/retry behavior, conversation-message handling, tests, and trace fields.

### Deployed application

- Vercel production URL: [https://tool-response-engineering.vercel.app](https://tool-response-engineering.vercel.app)
- Repository: [pavan2002-veeraveni/tool-response](https://github.com/pavan2002-veeraveni/tool-response)
- The inspected Vercel deployment was Ready. Its same-origin routes are configured in `vercel.json`; data on the Vercel SQLite path is not durable.
- The Vercel CLI deploy command documented in [`docs/deployment.md`](deployment.md) requires an authenticated CLI and linked/created project. This report does not imply a Vercel deploy was run as part of the current documentation edit.

## 10. Testing and verification

### Automated tests

The repository has one backend test file, [`backend/tests/test_domain.py`](../backend/tests/test_domain.py), with 16 tests:

| Test(s) | What is asserted |
|---|---|
| `test_envelope_success_and_failure` | Envelope keys, typed transient failure, and redaction in data/error/meta. |
| `test_budget_is_enforced_and_marked` | Output remains within budget, truncation is flagged and deterministic, and invalid budgets raise. |
| `test_shape_summarizes_scalar_fields_before_text_truncation` | Scalar summary is retained within the budget and marked summarized/truncated. |
| `test_sensitive_fields_are_redacted` | Credential-like field keys are redacted while measurement keys remain. |
| `test_vercel_database_uses_writable_ephemeral_path_by_default` | Vercel `/tmp` default and explicit `DATABASE_PATH` override. |
| `test_run_cache_key_is_stable_and_scoped` | Stable cache key for identical canonical input; different args/run IDs produce different keys. |
| `test_cache_hit_and_miss_are_traced` | Repeated identical success is a hit after a miss and both trace events are stored. |
| `test_guardrails_quarantine_retry_timeout_and_step_cap` | Quarantine, retry delays, timeout, fatal category, truncation, four-step cap, and natural completion below cap. |
| `test_fixture_success_and_invalid_argument` | Standard fixture success, unknown fixture identifier, malformed args, and runner mode/budget/step validation. |
| `test_store_serializes_concurrent_trace_writes` | 40 concurrent SQLite trace writes are serialized; this does not test parallel tool dispatch. |
| `test_invalid_planned_arguments_are_quarantined_before_dispatch` | Invalid planner arguments are quarantined and not dispatched. |
| `test_every_fixture_returns_a_typed_envelope` | All ten assessment goals return the standard envelope contract. |
| `test_ablation_is_generated_for_ten_goals` | Ten raw/shaped cases, actual-observation scoring, budget, truncation/summarization, run persistence, and traces. |
| `test_unknown_goal_is_rejected_by_api` | Unsupported standard goal returns HTTP 422. |
| `test_invalid_run_limits_are_rejected_by_api` | Invalid budget/steps/scenario and extra request property return HTTP 422. |
| `test_api_run_is_persisted_with_correlated_traces` | Health and run API flow, persisted run, and expected correlated events. |

Exact local command and observed output during this documentation task, from `backend/`:

```text
python -m pytest -q
................                                                         [100%]
16 passed in 3.12s
```

The inspected [GitHub Actions run](https://github.com/pavan2002-veeraveni/tool-response/actions/runs/52712591125) for application commit `6feb56451899afc796e1f53bed38c435bda8d31b` also reports success for backend dependency installation, `pytest -q`, assessment evidence generation/upload, frontend `npm ci` and `npm run build`, and backend/frontend image publication. The gated Azure deployment job was skipped. No separate frontend test suite exists.

### Coverage boundaries for requested cases

| Case | Evidence and result |
|---|---|
| Success and failure envelope | Automated test; pass. |
| Parallel tool calls | **Not implemented/tested.** Concurrent trace-write test is not a substitute. |
| Unknown tool / malformed arguments | Invalid planner name/arguments are quarantined; direct schema/fixture-invalid argument cases return user-fixable errors; tests pass. |
| Arbitrary tool exception | **No generic exception wrapper or focused test.** The current tool functions are deterministic map lookups and explicit simulations. |
| Timeout | 250 ms simulated timeout; trace and non-retryable envelope asserted. |
| Retry | Simulated transient failures with 100 ms and 200 ms delays; asserted. |
| Budget | Shaping budget and invalid budget checks are tested; invalid API budget is 422. There is no `budget.rejected` trace event or prompt-input budget. |
| Step/hop cap | Guardrail path stops at four steps and records `agent.step_cap`; asserted. Standard path is one call. |
| Final-output validation | **Not implemented.** Planner request validation exists; there is no generated final model answer to validate. |

### Manual and external checks

The following checks were performed/inspected separately from pytest:

- PowerShell smoke check of the live Vercel root and API:

  ```powershell
  $base='https://tool-response-engineering.vercel.app'
  $health=Invoke-RestMethod -Uri "$base/api/health" -TimeoutSec 20
  $goals=Invoke-RestMethod -Uri "$base/api/goals" -TimeoutSec 20
  $ui=Invoke-WebRequest -Uri $base -UseBasicParsing -TimeoutSec 20
  ```

  Observed: UI HTTP status **200**, health `{"status":"ready","database":"sqlite","provider":"deterministic local fixture"}`, and **10** goals.
- `vercel inspect tool-response-engineering-d81hxf2oj.vercel.app` reported the production deployment **Ready**, with the alias `https://tool-response-engineering.vercel.app`.
- The GitHub Actions run for the inspected application commit was inspected at run and job level; backend, frontend, and two image-publish jobs succeeded; Azure deployment was skipped by its gate.
- The existing [`docs/results.md`](results.md) records earlier Compose build and HTTP smoke checks. They were not rerun as part of this document edit; consult that report for the prior result and command.

## 11. Results and evidence

The saved evidence report and latest CI artifact show the following deterministic fixture results:

| Mode | Goals passing | Rubric success rate | Mean estimated tokens | Mean local lookup duration |
|---|---:|---:|---:|---:|
| Raw | 10/10 | 100% | 18.4 | 0.01 ms |
| Shaped, 20-token budget | 10/10 | 100% | 16.7 | 0.01 ms |

Both modes pass all ten expected-substring checks, so shaping did **not** improve success rate on this fixture set. Shaped results use 1.7 fewer estimated tokens per goal on average (about 9.2%); two of ten shaped results are summarized/truncated by retaining scalar fields. The 0.01 ms figure is rounded local-fixture timing and is not a provider latency benchmark. No provider token cost, real-model success rate, or remote latency was collected.

The evidence artifact records a standard one-step successful run, a four-step guardrail run that reaches the step cap, a repeated identical call with a cache miss followed by a hit, and all per-goal raw/shaped observations. The guardrail trace includes quarantine, two retries, a 250 ms timeout, a fatal error, budget truncation, and the cap event. Refer to [`evidence/assessment-demo.json`](../evidence/assessment-demo.json) and the [Actions artifact/run](https://github.com/pavan2002-veeraveni/tool-response/actions/runs/52712591125).

The prior [`docs/results.md`](results.md) records a **94/100 self-assessment estimate**. This is not an examiner-awarded score or proof of 100% conformance. The omissions documented here—especially the lack of a real model/tool protocol, parallel dispatch, generic exception handling, and final-output validation—mean a full-compliance claim is not supported.

## 12. Limitations and improvements

1. **Implement a real model/tool conversation protocol.** Add a provider adapter behind an interface, provider-generated function schemas, assistant tool-call/tool-result message pairing, bounded multi-hop execution, and final answer validation. Keep credentials environment-only and add sanitized request/response traces.
2. **Harden tool execution policy.** Add a shared per-call deadline, explicit retry classification with configurable capped exponential backoff, safe conversion of arbitrary tool exceptions, and tests for exception/timeout/retry exhaustion paths.
3. **Add parallel dispatch only with explicit semantics.** Define concurrency limits, cancellation/timeouts, ordering, partial failures, idempotency, and cache behavior before dispatching multiple calls concurrently.
4. **Make budgets auditable.** Add input/context limits and a dedicated rejection trace; replace the byte heuristic with the target provider tokenizer when one is selected. Validate final observations/results with explicit schemas instead of a fixed `validation` marker.
5. **Use durable persistence for production.** Add a migration system and database versioning, a durable managed database, appropriate indexes/foreign keys, and multi-process-safe connection handling. The current Vercel SQLite path is ephemeral.
6. **Strengthen deployment security and operations.** Add authentication/rate limiting for public write endpoints, configure production secrets/approvals and Azure resources if that target is retained, and establish retention/monitoring/rollback procedures.
7. **Improve evaluation and UI verification.** Add a broader, independently reviewed task rubric, live-provider evaluation where supported, frontend tests, and an actual screenshot/video artifact. Keep fixture and live-provider measurements clearly separated.
8. **Improve reproducibility.** Pin Python package versions or add a lock/constraints file; npm already has a lockfile. Record exact runtime/toolchain versions for local and CI runs.

## 13. Reflection

The implementation was organized around the assessment's observable response contract rather than a theory-only explanation. Separating the envelope, redaction, token estimate, and shaping code into `core.py` made those behaviors easy to call and test. The service layer connects the primitives to fixture lookups, a run-scoped cache, error categories, persistence, and traces. The dashboard exposes observations and traces without requiring an assessor to infer behavior from source alone.

The most important design choice was deterministic local execution. It removes API-key and provider-availability requirements, makes policy cases reproducible, and permits the ten-goal comparison to run in CI. The trade-off is substantial: the implementation demonstrates response mechanics but not real model function calling. The planner is a fixed goal mapping, failure cases are simulations, and ablation judges expected substrings rather than an agent completing a goal. This distinction is essential when interpreting the 10/10 results.

Testing verifies the envelope, redaction, shaping, cache identity/hits, request validation, trace persistence, and simulated retry/timeout/step-cap behavior. The ten-goal run shows equal rubric success in raw and shaped modes while lowering estimated tokens. That is evidence of compactness, not proof that shaping improves real agent success. The byte-based estimate and 0.01 ms local timing are not provider measurements.

The review also exposed boundaries that a polished demo can obscure: no parallel dispatch, provider conversation protocol, generic exception wrapper, final-answer validator, migrations, or durable Vercel database. These gaps are documented rather than inferred as complete from UI pipeline labels. Next, add a real provider abstraction and strict tool/result schemas with tests, then durable persistence and deployment controls. Define timeout, cancellation, ordering, and partial-failure rules before introducing parallelism. This is a useful runnable assessment prototype, but production readiness and 100% rubric completion are not established.

## 14. Submission checklist

- [x] Application source and Docker/Compose configuration exist.
- [x] Backend dependencies are declared in [`backend/requirements.txt`](../backend/requirements.txt); frontend dependencies have [`frontend/package-lock.json`](../frontend/package-lock.json).
- [ ] Dependencies are fully pinned: **partial**. Python requirements use version ranges rather than an exact lock/constraints file.
- [x] Automated backend tests exist and the 16-test command passed.
- [x] Sanitized-key trace/evidence output exists at [`evidence/assessment-demo.json`](../evidence/assessment-demo.json); note the redactor is key-name-based and fixture-only.
- [x] README and implementation, execution, testing, results, system design, deployment, and assessment documentation exist.
- [x] Public GitHub repository is accessible: [pavan2002-veeraveni/tool-response](https://github.com/pavan2002-veeraveni/tool-response).
- [x] GitHub Actions CI and image publication for the inspected application commit succeeded: [run 52712591125](https://github.com/pavan2002-veeraveni/tool-response/actions/runs/52712591125).
- [x] Public Vercel app is live and passed the documented root/health/goals smoke checks: [tool-response-engineering.vercel.app](https://tool-response-engineering.vercel.app).
- [ ] Azure staging/production deployment: **pending/externally blocked**; the latest deployment job was skipped because the gate and external Azure configuration are not enabled.
- [ ] Loom/YouTube demo or saved screenshot: **pending**; none is present in the repository.
- [ ] Real model/provider integration, provider traces, parallel tool dispatch, and final-output validation: **not implemented**.

### Assessor-facing summary

The repository runs a React/FastAPI/SQLite fixture application with typed tool envelopes, deterministic observation shaping, simulated error policies, per-run caching, trace persistence, and a ten-goal raw/shaped measurement. The 16 backend tests passed; the inspected application commit's GitHub Actions run passed backend/frontend checks and image publishing; the public Vercel UI and readiness/goals endpoints responded successfully. The application does not yet implement real LLM function calling, assistant/tool message pairing, parallel dispatch, generic tool-exception handling, final-output validation, durable Vercel persistence, or an Azure deployment. Results are reproducible fixture evidence, not proof of 100% production or assessment compliance.
