# Documentation

This folder documents the current Tool Response Engineering application. The source code and automated tests remain authoritative if behavior changes.

## Guides

- [Complete project assessment](project-assessment.md) — end-to-end requirements mapping, architecture, API/data model, function calling, reliability, setup, test results, evidence, limitations, and submission status.
- [Codebase map](codebase.md) — files, modules, and responsibilities.
- [System design](system-design.md) — runtime components, request flows, storage, and boundaries.
- [Implementation](implementation.md) — envelopes, shaping, validation, errors, retries, cache, traces, and ablation.
- [Execution](execution.md) — prerequisites, local development, Docker Compose, ports, and API entry points.
- [Testing](testing.md) — test commands and coverage by assessment requirement.
- [Results](results.md) — latest recorded measurements, evidence, and known limitations.
- [Deployment and CI/CD](deployment.md) — images, workflow triggers, registry delivery, and deployment boundary.

## Start here

For a quick local start, use `docker compose up --build` from the project root and open `http://localhost:8080`. If the default ports are occupied, see [Execution](execution.md).
