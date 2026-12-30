# Codebase map

The application is a React dashboard backed by a FastAPI service. The backend uses a deterministic local fixture provider and SQLite so the assessment can be run without external credentials or network services.

| Path | Responsibility |
|---|---|
| `frontend/src/ui.tsx` | Dashboard views, run controls, response inspection, guardrail view, ablation table, and trace display. |
| `frontend/src/main.tsx` | React application entry point. |
| `frontend/src/style.css` | Dashboard styles. |
| `frontend/vite.config.ts` | Vite development server and `/api` proxy to the local backend. |
| `frontend/package.json` / `frontend/package-lock.json` | Frontend dependencies and reproducible npm install. |
| `frontend/Dockerfile` | Multi-stage Vite build and Nginx static runtime. |
| `frontend/nginx.conf` | Static SPA fallback and `/api/` reverse proxy to the Compose backend. |
| `backend/app/core.py` | Typed tool errors/responses, envelope construction, secret-key redaction, stable call identity, token estimate, and observation shaping. |
| `backend/app/service.py` | Goal fixtures, tool-specific argument schemas, run runner, tool policies, in-memory per-run cache, thread-serialized SQLite store, structured traces, and raw/shaped ablation. |
| `backend/app/main.py` | FastAPI request schemas, validation, routes, and response serialization. |
| `backend/tests/test_domain.py` | Unit and API contract tests for the assessment behaviors. |
| `backend/assessment_demo.py` | One-command end-to-end demonstration and evidence generator. |
| `backend/requirements.txt` | Python runtime and test dependencies. |
| `backend/Dockerfile` | Python/FastAPI container image. |
| `docker-compose.yml` | Frontend/backend services, persistent SQLite volume, and configurable host ports. |
| `.github/workflows/ci-cd.yml` | Backend tests, assessment artifact, frontend build, and GHCR image publishing. |
| `evidence/assessment-demo.json` | Latest generated run, trace, cache, guardrail, and ablation evidence. |

## Backend source boundaries

- `core.py` contains reusable response primitives; it does not call the fixture provider.
- `service.py` owns execution policy and persistence. Tool and goal data live in `FIXTURES` and `GOALS`.
- `main.py` is the HTTP boundary. Invalid run parameters and unknown standard goals are rejected before execution.
- `tests/test_domain.py` exercises the service directly and through FastAPI's in-process test client.

## Data locations

SQLite is created at `backend/data/tool_response.db` for direct local runs by default. Compose sets `DATABASE_PATH=/data/tool_response.db` and mounts the `tool-data` named volume at `/data`. The generated assessment report is written under `evidence/`.
