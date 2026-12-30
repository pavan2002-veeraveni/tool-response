# Execution guide

## Prerequisites

- Python 3.10 or newer
- Node.js 20 or newer with npm
- Docker Compose v2 for container execution (optional)

No external API key is required for the deterministic local fixture.

## Run with Docker Compose

From the project root:

```powershell
docker compose up --build
```

Open the dashboard at `http://localhost:8080`. The backend is available at `http://localhost:8000`; its interactive API docs are at `http://localhost:8000/docs`.

Host ports can be overridden when the defaults are occupied:

```powershell
$env:BACKEND_PORT = "18771"
$env:FRONTEND_PORT = "18772"
docker compose up --build -d
```

Then open `http://localhost:18772`. Compose stores SQLite in the `tool-data` named volume. Stop the services with `docker compose down`; this keeps the volume. `docker compose down -v` removes the volume and its stored run data.

## Run for local development

Backend, from the project root:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `http://localhost:8000`. Configure `DATABASE_PATH` or `FRONTEND_ORIGIN` through environment variables when needed.

## Assessment commands

Run backend tests:

```powershell
Set-Location backend
python -m pytest -q
```

Generate run and ablation evidence:

```powershell
Set-Location backend
python assessment_demo.py
```

The report is written to `evidence/assessment-demo.json` at the project root. Build the production frontend with `npm ci` followed by `npm run build` in `frontend/`.
