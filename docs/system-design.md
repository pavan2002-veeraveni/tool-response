# System design

## Components

```mermaid
flowchart LR
    User --> UI[React + TypeScript dashboard]
    UI -->|/api requests| Nginx[Nginx frontend container]
    Nginx -->|/api/* proxy| API[FastAPI service]
    API --> RequestSchema[Request validation]
    RequestSchema --> Runner[Run orchestrator]
    Runner --> Planner[Deterministic local planner]
    Planner --> PlanSchema[PlannedToolCall validation]
    PlanSchema --> Cache[Run-scoped response cache]
    Cache --> Tools[Fixture tool functions]
    Tools --> Envelope[Typed response envelope]
    Envelope --> Shape[Redact and shape observation]
    Shape --> Store[(SQLite runs, traces, ablations)]
    Store --> API
    API --> UI
```

In development, Vite serves the frontend and proxies `/api` directly to FastAPI. In Compose, Nginx serves the compiled SPA and proxies `/api/` to the backend service by its Compose DNS name.

## Standard run sequence

1. The dashboard submits a scenario, a known goal, an observation budget, and a step limit.
2. FastAPI validates the body. `RunRequest` rejects unknown fields, unsupported scenarios, out-of-range budgets, and invalid step limits. Standard goals must match the published goal list.
3. The service creates a persistent run ID and a `Runner`.
4. The local planner's candidate tool request is validated against `PlannedToolCall` before dispatch.
5. `Runner.call` calculates a canonical tool/argument identity scoped by run ID, checks the run-local cache, and either logs a cache hit or executes the fixture.
6. The result is returned as `{ok, data, error, meta}`. Errors carry a code, category, retryability flag, and optional details.
7. The runner redacts sensitive-key values and shapes observations to the requested token estimate. Truncation is represented in the observation and trace.
8. Run summaries and structured events are persisted to SQLite and returned to the dashboard.

## Guardrails path

The guardrail scenario uses a deterministic five-entry plan. It includes an invalid tool name to exercise schema rejection/quarantine, two transient failures followed by success, a 250 ms timeout fixture, a fatal failure, and a final valid fixture lookup. A requested step limit of four stops before the fifth entry and records `agent.step_cap`; a limit of six allows the plan to finish without claiming the cap was hit.

## Persistence model

SQLite contains three tables:

- `runs`: run ID, scenario, status, JSON summary, and creation time.
- `traces`: ordered, run-correlated structured events with redacted JSON payloads.
- `ablations`: persisted ablation report and creation time.

Each raw and shaped ablation execution has a normal run ID. Its events can be read through the run endpoints as well as the aggregate ablation report.

## Trust and runtime boundaries

- No model API key or external provider is read by this demo.
- Planner output is schema-validated before tool dispatch; unknown tools are quarantined.
- SQLite persistence and all fixture operations are local.
- Compose keeps SQLite in a named volume. It is suitable for the single-process demo, not a multi-replica production database.
- The UTF-8 token estimator is deterministic but is not a model tokenizer.
