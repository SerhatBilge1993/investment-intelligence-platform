# CLAUDE.md

Guidance for Claude sessions working in this repository.

## What this is

Investment Intelligence Platform: self-hosted decision support for a long-term investor using a Swedish investment savings account (ISK). Open source under Apache-2.0. Deployment configuration for the owner's homelab lives in a separate private GitOps repository, not here.

## Non-negotiables

- Never build order placement, automatic trading or broker logins. Never ask for, store or handle broker passwords, BankID or TOTP secrets.
- No unofficial broker APIs and no scraping that breaks terms of service. Use a data source only if its terms clearly allow automated retrieval and local storage. Licence-unclear sources such as yfinance are excluded.
- Never invent financial data. Missing values stay null, are shown as missing and are never treated as zero.
- Every stored datapoint records its source and retrieval time. Reported figures also record the period and the publication date, so analyses never use data before it was public.
- Money and quantities use exact decimals: PostgreSQL NUMERIC and Python Decimal, never floats.
- No personal data in git: no real transactions, holdings, account numbers or broker exports. Tests use synthetic data.
- Zero monthly cost: no paid APIs, paid hosting or cloud platforms.

## Conventions

- Code, comments, commit messages and repository docs in English. The user interface is in Swedish.
- Conventional Commits. Small pull requests that include tests.
- Claude may merge pull requests that only change application code once CI is green. Changes to security, secrets, CI permissions or infrastructure wait for the owner's approval.

## Architecture

Modular monolith: a FastAPI API and a scheduler worker built from the same Python package, a React, TypeScript and Vite frontend, and PostgreSQL. Images are published to GHCR and deployed to k3s with Helm and Argo CD. Renovate keeps dependencies current and Trivy scans images. Architecture decisions are recorded in `docs/adr/` as they are made.
