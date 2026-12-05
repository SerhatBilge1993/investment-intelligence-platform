# 1. Modular monolith in one Python package

- Date: 2026-12-05
- Status: Accepted

## Context

The platform has one owner and runs on a single small homelab VM (4 cores, 10 GiB RAM) at zero monthly cost. It needs an HTTP API, a scheduled worker that fetches data within free quotas, CSV import, and a frontend. Correctness rules apply everywhere: exact decimals, missing values as null, and provenance on every stored value.

## Decision

- One Python package, `iip`, under `src/`. The FastAPI API and the scheduler worker are separate processes started from the same package and the same container image.
- Inside the package, modules such as imports, data sources and portfolio talk through Python interfaces, not over the network.
- The frontend is React, TypeScript and Vite in its own directory, and talks only to the API.
- Tooling: uv with a committed lock file, Ruff for linting and formatting, mypy in strict mode and pytest. CI runs all four on every pull request with read-only permissions.
- The API is decision support only. A test fails the build if any route path contains words such as `order`, `trade`, `broker` or `bankid`.

## Consequences

- One image, one CI pipeline and one deployment keep operations simple on a small machine.
- Module boundaries are kept by convention and review, not by the network. A module can be split out later if it ever needs to scale on its own.
- The lock file makes builds reproducible; Renovate will propose dependency updates as pull requests.
