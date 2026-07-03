# Smart Analytics Agent

Smart Analytics turns plain-English business questions into reviewable, read-only SQL. Every query is validated, bounded, cryptographically approved, and shown to the user before it reaches MySQL.

## Why this project exists

Business users often need a simple answer without waiting for an analyst, while data teams need control over what an AI system can execute. Smart Analytics combines natural-language access with a visible human approval checkpoint and server-enforced query policy.

## Highlights

- Gemini-powered semantic interpretation for varied natural-language analytics questions
- Deterministic local fallback for common questions when the model is unavailable
- Short-lived approvals bound to the exact question and SQL
- AST-based table, column, statement, and function allow-listing
- Read-only database transaction, query timeout, and maximum result size
- Plain-English summary, responsive result table, lightweight charts, and CSV export
- Request IDs, liveness/readiness endpoints, typed API contracts, tests, and CI
- Docker Compose environment with seeded sample data and a least-privilege MySQL user

## Architecture

```mermaid
flowchart LR
    U["React analytics workspace"] -->|question| G["SQL generation service"]
    G --> P["AST policy and row limit"]
    P -->|SQL + signed approval| U
    U -->|exact approved query| V["Signature and policy verification"]
    V --> D[("Read-only MySQL user")]
    D --> R["Summary, table, chart, CSV"]
    R --> U
```

The browser cannot approve arbitrary SQL: `/execute-sql` requires a valid server-issued token containing hashes of both the question and canonical query. Query validation is repeated immediately before execution.

## Quick start with Docker

Requirements: Docker Desktop with Compose.

```bash
docker compose up --build
```

Open `http://localhost:4173`. The API documentation is available at `http://localhost:8002/docs`.

The Compose environment is intentionally local-only. Change every included development password and `APPROVAL_SECRET` before deploying it anywhere shared.

## Deploy to Render with external MySQL

The repository includes a Render Blueprint that creates:

- `smart-analytics-api-harry16102003`: a free FastAPI web service
- `smart-analytics-web-harry16102003`: a free React static site

Create an external MySQL service first. Aiven's free MySQL tier is suitable for a portfolio deployment:

1. Create an Aiven account and a free MySQL service.
2. Open its **Quick connect** panel and note the host, port, username, and password.
3. Connect to its `defaultdb` database and run `infra/cloud_schema.sql`.
4. In Render, choose **New > Blueprint** and select this GitHub repository.
5. Render reads `render.yaml`. Enter the requested Gemini and database credentials.
6. After both services become live, open the static-site URL and verify the data-source status.

Render environment values:

| Key | Value |
| --- | --- |
| `GEMINI_API_KEY` | Your Gemini API key |
| `DB_HOST` | Aiven MySQL host, without protocol |
| `DB_PORT` | Aiven MySQL port |
| `DB_USER` | Aiven MySQL username |
| `DB_PASSWORD` | Aiven MySQL password |
| `DB_NAME` | `defaultdb` |

For certificate verification, download the provider CA certificate, add it to the Render API service as a secret file named `ca.pem`, and set `DB_SSL_CA=/etc/secrets/ca.pem`. Never commit credentials or certificates.

## Local development

### Backend

```bash
copy .env.example .env
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn backend.app.main:app --reload --port 8002
```

Configure the database values in `.env`. `GEMINI_API_KEY` is optional for built-in questions; it is required for open-ended SQL generation.

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

Vite runs at `http://localhost:5173` and uses `http://127.0.0.1:8002` by default. Set `VITE_API_URL` to override the API origin.

## Quality checks

```bash
pytest
ruff check .
cd frontend
npm run lint
npm run build
```

GitHub Actions runs the same backend and frontend checks on pull requests and pushes to `main`.

## API workflow

1. `POST /generate-sql` accepts a question.
2. The server generates and canonicalizes a bounded `SELECT` query.
3. The response contains the SQL and a short-lived approval token.
4. The user reviews the SQL.
5. `POST /execute-sql` verifies that neither the question nor SQL changed.
6. The server runs the query in a read-only transaction and returns structured results.

Health endpoints:

- `GET /live` checks that the API process is alive.
- `GET /health` checks API and database readiness.

## Security model

- `.env` and local build artifacts are excluded from Git.
- The database account receives `SELECT` only on the analytics table.
- Only one parsed `SELECT` statement is accepted.
- Tables, columns, and dangerous functions are allow-listed or blocked.
- Cross-schema access, file output, and locks are rejected.
- Results are capped and queries have a server-side timeout.
- Approval tokens expire and use an HMAC signature.
- Logs contain request metadata, not database rows or user questions.

For a real multi-user deployment, add identity-provider authentication, role-based dataset access, persistent audit events, secret-manager integration, and rate limiting at the gateway.

## Repository layout

```text
backend/app/       FastAPI routes, analytics, policy, database, and schemas
frontend/src/      React analytics workspace
infra/init.sql     Local schema, sample rows, and read-only user
tests/             Unit and API contract tests
.github/workflows/ Continuous integration
```

## Current scope

The included schema demonstrates transaction analytics on one table. The policy is deliberately narrow; adding a dataset requires explicitly extending the schema description and allow-lists. This keeps expansion intentional and auditable.
