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

## Vercel deployment

The root `vercel.json` uses Vercel Services to route `/api/*` to the FastAPI service and other paths to the Vite frontend. Deploy the repository root as one Vercel project with the logged-in CLI:

```powershell
vercel deploy --prod --yes --project tool-response-engineering --create-if-missing
```

The backend uses `/tmp/tool_response.db` by default on Vercel because the function filesystem is ephemeral; set `DATABASE_PATH` only if a persistent external store is added. Current run, trace, and ablation data is not durable across function cold starts or instances. This deployment is suitable for the deterministic demo, not durable production workloads.

## GitHub Actions workflow

`.github/workflows/ci-cd.yml` tests the backend and frontend, generates assessment evidence, and publishes both container images to GHCR. After images publish, it can deploy them to existing Azure Container Apps:

- Pushes to `main` deploy staging automatically when the repository variable `AZURE_DEPLOY_ENABLED` is set to `true`.
- `workflow_dispatch` offers a `staging` or `production` target. Production runs use the `production` GitHub Environment; configure required reviewers there to enforce approval.
- Both app images are updated by commit SHA, then the frontend `/api/health` route is smoke-tested.

The app must first be provisioned in Azure; this workflow updates existing Container Apps and does not create Azure resources. Until configured, deployments remain disabled because `AZURE_DEPLOY_ENABLED` is unset.

Configure GitHub Environments named `staging` and `production`, and add these **environment secrets** to each:

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
GHCR_PULL_USERNAME
GHCR_PULL_TOKEN
```

Use an Azure federated identity credential (OIDC; no client secret) with subjects `repo:pavan2002-veeraveni/tool-response:environment:staging` and `repo:pavan2002-veeraveni/tool-response:environment:production`. Grant it permission to update the target Container Apps. `GHCR_PULL_TOKEN` should be a package-read-only token that can pull this repository's private GHCR packages.

Add these **environment variables** for each environment:

```text
AZURE_RESOURCE_GROUP
AZURE_BACKEND_APP
AZURE_FRONTEND_APP
AZURE_BACKEND_API_ORIGIN
AZURE_FRONTEND_ORIGIN
```

The backend and frontend apps must already exist in a network configuration where the frontend can reach the backend API origin. The frontend image accepts `BACKEND_API_ORIGIN` at runtime; Compose defaults it to `http://backend:8000`. Configure staging and production values independently. `AZURE_FRONTEND_ORIGIN` is the public frontend origin, including `https://`, and is used for backend CORS and the post-deploy health check.

The pipeline runs for pushes to `main` or `master`, version tags matching `v*`, pull requests, and manual dispatch. Pull requests validate only; image publishing is skipped. Push and manual runs can publish these packages:

```text
ghcr.io/<owner>/<repository>-backend
ghcr.io/<owner>/<repository>-frontend
```

Images receive branch/tag and `sha-<commit>` tags. Publishing uses the workflow's `GITHUB_TOKEN` with `packages: write`.

## Deployment boundary

The deployment workflow does not provision infrastructure or configure Azure federated credentials, GHCR package access, ingress, GitHub Environment approvals, or persistent storage. The application currently uses SQLite: production must mount durable storage, set `DATABASE_PATH` to that mount, and keep the backend to a single replica. Without those settings, run data can be lost when an instance is replaced. Production operators should also configure TLS/ingress, health checks, and rollback policy.
