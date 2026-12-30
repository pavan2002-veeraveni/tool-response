# Testing guide

## Automated suite

From `backend/`:

```powershell
python -m pytest -q
```

The current suite has 15 tests:

| Area | Coverage |
|---|---|
| Envelope | Success and typed failure contracts; all fixed fixture tools return the envelope shape. |
| Budgeting | Deterministic output under budget, truncation metadata, and rejection of invalid budgets. |
| Secret hygiene | Credential-like keys are redacted; `token_count` and `tokenizer` metadata remain visible. |
| Cache | Canonical identity is stable and scoped by arguments and run ID; cache hit/miss events are persisted. |
| Error policy | Invalid planner name/arguments are quarantined before dispatch; retryable transient errors use 100/200 ms backoff; fatal errors are not retried; timeout emits a trace and is non-retryable. |
| Step limit | Hitting the four-step cap is logged; a five-step plan with a limit of six completes without a false cap event. |
| Fixture behavior | Valid goal execution, invalid fixture arguments, and direct runner limit/mode validation. |
| Persistence concurrency | Concurrent trace writes are serialized through the shared SQLite connection. |
| Ablation | Ten raw/shaped goals, actual-observation scoring, budget limits, truncation, run summaries, and correlated trace persistence. |
| HTTP contract | Health/run flow, unknown-goal rejection, invalid scenario/limits/extra fields, and persisted run details. |

## Frontend build

From `frontend/`:

```powershell
npm ci
npm run build
```

## Container and HTTP smoke checks

From the project root, `docker compose up --build` builds both images. Verify the app through Nginx and the backend directly:

```powershell
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest -UseBasicParsing http://localhost:8080/
```

If custom ports are set, use those values in the URLs. The health endpoint should return `status: ready`; the UI should respond with HTTP 200. A standard run, guardrail run, and ten-goal ablation can be exercised from the dashboard or the `/api/runs` and `/api/ablations` endpoints.

## Evidence output

`python assessment_demo.py` regenerates `evidence/assessment-demo.json`, including a standard run, guardrail traces, a repeated-call cache demonstration, and per-goal raw/shaped measurements. IDs and timestamps vary by run; the fixture results and aggregate success/token counts are reproducible.
