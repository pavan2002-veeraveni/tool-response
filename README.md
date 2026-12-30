# Tool Response Engineering Lab

A runnable full stack application for Topic 12: build and integrate tool responses in code. It demonstrates typed response envelopes, observation shaping, error policy, run-scoped caching, structured traces and a measured raw-versus-shaped comparison over ten reproducible goals.

Detailed system, implementation, execution, testing, results, and deployment documentation is in [`docs/README.md`](docs/README.md).

The app runs without credentials or network access. Its provider is explicitly labeled **deterministic local fixture**. No provider key is read or required by the current implementation.

## Architecture

- `frontend/`: React + TypeScript + Vite dashboard and typed fetch client.
- `backend/app/core.py`: envelope, error, canonical cache identity, redaction and deterministic UTF-8 token estimator.
- `backend/app/service.py`: local fixtures, execution policy, retries/timeouts, run-scoped cache, traces, SQLite repository and ablation evaluator.
- `backend/app/main.py`: FastAPI schemas and REST boundary.
- `data/`: local SQLite file created on first backend run (or Docker named volume).
- `evidence/assessment-demo.json`: output from the reproducible assessment command.

The implementation follows the supplied workflow: UI request validation → API schema/run ID → step cap → local planner → model-output validation/quarantine → canonical tool call → run cache → bounded tool execution/error policy → raw result validation → token budget shaping → typed envelope → trace and run persistence → summary/ablation. Components map to the supplied architecture: React UI and API client; FastAPI routes; run orchestration/agent loop; provider adapter represented by the labeled fixture planner; tool execution and policy; shaper; per-run cache; trace service; repository and SQLite persistence.

SQLite is the zero-setup default. `DATABASE_PATH` can be set to a mounted persistent path. For PostgreSQL deployment, replace the isolated `Store` repository adapter in `backend/app/service.py` with a PostgreSQL implementation and configure its connection string through the environment; PostgreSQL is not bundled in this demo.

## Prerequisites

- Python 3.10 or newer
- Node.js 20 or newer and npm
- Docker Compose (optional, for the one-command full-stack startup)

## Start the full stack

From the repository root:

```sh
docker compose up --build
```

Open `http://localhost:8080`. The API is available at `http://localhost:8000`; interactive API docs are at `/docs`.
If either port is already in use, set `FRONTEND_PORT` and/or `BACKEND_PORT` before running Compose.

## Live Vercel deployment

The application is live at [https://tool-response-engineering.vercel.app](https://tool-response-engineering.vercel.app). Vercel Services routes the frontend and FastAPI backend under the same origin; `/api/health` is the readiness endpoint.

Deploy updates with the Vercel CLI from the repository root:

```sh
vercel deploy --prod --yes --project tool-response-engineering
```

Vercel's function filesystem is ephemeral, so run, trace, and ablation records may disappear after cold starts or across instances. Use a durable database before relying on persistence in production. See [`docs/deployment.md`](docs/deployment.md).

## Direct development

Backend terminal:

```sh
cd backend
python -m venv .venv
# Activate .venv for your shell, then:
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend terminal:

```sh
cd frontend
npm ci
npm run dev
```

Vite serves at `http://localhost:5173` and proxies `/api` to the backend. Copy `.env.example` to `.env` if you want to configure paths or the CORS origin. Secrets belong in environment variables; the current local fixture does not consume them.

## Assessment evidence

One command runs the local assessment workflow, persists demo data in SQLite, and writes a machine-readable report:

```sh
cd backend
python assessment_demo.py
```

The output includes a standard goal execution, a guardrail execution (quarantine, retry, timeout, fatal error and step-cap trace events), and the actual ten-goal ablation. Saved evidence: `evidence/assessment-demo.json`.

Run automated deterministic checks:

```sh
cd backend
pytest -q
```

Build the production frontend:

```sh
cd frontend
npm ci
npm run build
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | readiness and active fixture provider |
| GET | `/api/goals` | fixed reproducible goal list |
| POST | `/api/runs` | execute a standard or guardrails run |
| GET | `/api/runs` | list persisted runs |
| GET | `/api/runs/{run_id}` | run summary and correlated traces |
| GET | `/api/runs/{run_id}/traces` | structured trace events |
| POST | `/api/ablations` | execute and persist ten-goal raw/shaped comparison |
| GET | `/api/ablations/{ablation_id}` | retrieve a persisted comparison |

All tool results have `ok`, `data`, `error`, and `meta` fields. Run request bodies are schema-validated, capped, and reject unsupported scenarios. FastAPI returns machine-readable validation errors. CORS is limited to `FRONTEND_ORIGIN`.

## Measurements and limits

The ablation runs every fixed goal in both modes against the same deterministic fixture, shapes to a 20-token budget, and evaluates the expected-substring rubric against each mode's actual observation. Each run ID and its traces are persisted for inspection. The token estimator is an offline deterministic approximation: `ceil(UTF-8 bytes / 4)`; it is not a model tokenizer. Shaping marks and bounds oversized observations. Raw and shaped scores are measured, not hard-coded. Local lookup latency is recorded but does not represent a networked model/tool provider. The fixtures intentionally exercise workflows without pretending an external provider is connected.

The guardrail scenario logs a quarantined malformed output, a retry event with bounded increasing delays, typed timeout and fatal envelopes, and a terminal step-cap event. Tests cover envelope shape, budget enforcement, scoped/stable cache keys, fixture validation, quarantine/retry/timeout/step-cap and ablation structure. Cache hit/miss paths are observable in traces; the current one-tool standard run does not repeat the same call, so a hit can be created by repeated identical calls within a run in the service.

## CI/CD

`.github/workflows/ci-cd.yml` runs backend tests and assessment evidence generation, builds the frontend, and publishes backend and frontend container images to GitHub Container Registry after both checks pass. Images are published for pushes to `main`/`master`, version tags (`v*`), and manual runs; pull requests run validation only. The package names are `ghcr.io/<owner>/<repository>-backend` and `ghcr.io/<owner>/<repository>-frontend`, tagged with the branch or version and commit SHA. GitHub Actions' `GITHUB_TOKEN` is used for registry publishing. Once Azure Environments, OIDC credentials, and deployment settings are configured, `main` can deploy staging automatically; a manual dispatch can target staging or production, with production gated by its GitHub Environment approval rules. See [`docs/deployment.md`](docs/deployment.md) for the setup contract and SQLite production caveats. Deployments remain disabled until the repository variable `AZURE_DEPLOY_ENABLED` is set to `true`.

## Assessment-to-feature mapping

| Requirement | Implementation |
|---|---|
| Typed response envelope | `ToolResponse` and `envelope()` in `backend/app/core.py` |
| Token count and shape budget | `token_count()` and `shape()` with truncation metadata |
| Error categories and policies | typed transient/fatal/user-fixable errors in `Runner.call()` |
| Run-scoped cache | canonical JSON + SHA-256 including run scope |
| Ten-goal ablation | fixed `GOALS`; each raw/shaped fixture run computes rubric and measurements |
| Timeout, retry, step cap, quarantine | guardrails scenario and structured trace events |
| Persistence and trace IDs | SQLite run, ablation and trace tables |
| Secret hygiene | environment-only example placeholder; sensitive trace keys redacted |
| Workflow/architecture references | runtime stages/components are described above and surfaced in dashboard |
