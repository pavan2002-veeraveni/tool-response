# Deployment and CI/CD

## Container runtime

The application is a two-service Compose project:

- `backend/`: Python 3.12 slim image running Uvicorn/FastAPI on container port 8000.
- `frontend/`: Node 22 build stage creates the Vite bundle; Nginx serves it on container port 80 and proxies `/api/` to the backend.

Build and run locally:

```powershell
docker compose up --build
```

Compose publishes host port 8000 for the backend and 8080 for the frontend by default. Set `BACKEND_PORT` and `FRONTEND_PORT` to override those host ports. SQLite persists in the `tool-data` volume. The frontend and backend contexts have `.dockerignore` files to keep caches, local database files, and environment files out of images.

## GitHub Actions workflow

`.github/workflows/ci-cd.yml` has three jobs:

1. `backend`: setup Python 3.12, install `backend/requirements.txt`, run pytest and the assessment script, then upload the evidence JSON.
2. `frontend`: setup Node 22, run `npm ci`, and build the Vite app.
3. `publish-images`: only after both checks pass, matrix-build backend and frontend images and push them to GHCR.

The pipeline runs for pushes to `main` or `master`, version tags matching `v*`, pull requests, and manual dispatch. Pull requests validate only; image publishing is skipped. Push and manual runs can publish these packages:

```text
ghcr.io/<owner>/<repository>-backend
ghcr.io/<owner>/<repository>-frontend
```

Images receive branch/tag and `sha-<commit>` tags. Publishing uses the workflow's `GITHUB_TOKEN` with `packages: write`.

## Deployment boundary

The workflow delivers images to GHCR; it does not deploy them to a hosting account. No target platform, deployment credentials, or runtime environment was specified. Configure package visibility and any production rollout policy in the target environment. Production deployments should also evaluate persistent database requirements, TLS/ingress, process health checks, and concurrency controls.
