# Investment Intelligence Platform

Self-hosted, open-source decision support for long-term investing: portfolio and dividend tracking, rule-based suggestions for monthly savings, screening with transparent scoring, and simulations. It is built as a modular monolith and runs on a small homelab with GitOps.

> **Status:** planning. There is no application code yet.

## Principles

- **Decision support only.** The platform never places orders and never stores broker credentials. Every investment decision is made manually by the owner.
- **Free and licensed data.** A source is used only if its terms clearly allow automated retrieval and local storage. Unofficial broker APIs and scraping that breaks terms of service are not used.
- **No invented numbers.** Missing data is shown as missing and never treated as zero. Every stored value records its source and when it was retrieved.
- **No personal data in this repository.** Real transactions, holdings and exports stay on the owner's infrastructure. Tests use synthetic data.
- **Zero monthly cost.** Open-source components, self-hosted, no paid APIs or hosting.

## Planned stack

| Area | Choice |
| --- | --- |
| Backend | Python and FastAPI, with a scheduler worker in the same codebase |
| Frontend | React, TypeScript, Vite |
| Database | PostgreSQL (CloudNativePG on Kubernetes) |
| Deployment | k3s, Helm, Argo CD |
| CI and images | GitHub Actions, GHCR |
| Operations | Prometheus, Grafana, Loki, Tempo |

## License

Apache License 2.0. See [LICENSE](LICENSE).
