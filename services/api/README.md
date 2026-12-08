# RoleFizz API

FastAPI backend for RoleFizz. Phase 0 built the foundation: configuration,
logging, error contract, JWT verification, role guards, database session layer,
SQL schema, health endpoints, tests, and CI. Phase 1 adds the prototype spine:
résumé upload/scan/export with a one-free-export allowance, and Razorpay
test-mode payments.

## Requirements

- [uv](https://docs.astral.sh/uv/) (manages Python 3.12 automatically)
- PostgreSQL 16 — either the portable binaries this repo can download, an
  existing local server, or a Supabase database

Docker is not required for local development.

## Quick start

```bash
cd services/api

# Install dependencies (creates .venv with Python 3.12)
uv sync --all-groups

# Download/extract portable PostgreSQL 16, initialize, migrate, seed, mint tokens
uv run python scripts/dev_db.py init

# Run the API
uv run uvicorn app.main:app --reload --port 8000
```

`dev_db.py init` prints the `DATABASE_URL`, `SUPABASE_JWT_SECRET`, and one dev
token per role. Export the environment lines before starting uvicorn, or copy
`.env.example` to `.env` and fill in the values.

If the PostgreSQL zip is not present, download
`postgresql-16.9-1-windows-x64-binaries.zip` from
[EnterpriseDB](https://www.enterprisedb.com/download-postgresql-binaries) and
save it as `<repo>/.localdb/pg16.zip`, then run `dev_db.py setup`.

Already have a database? Skip the lifecycle commands and set `DATABASE_URL`
(`postgres://` URLs are normalized to `postgresql+asyncpg://`), then run:

```bash
uv run python scripts/dev_db.py migrate
uv run python scripts/dev_db.py seed
```

Other local commands: `start`, `stop`, `reset`, `url`.

## Tests

```bash
uv run pytest
```

The suite rebuilds the `public` and `auth` schemas once per session, applies
every SQL migration, seeds four demo profiles, and runs unit + integration tests
against the ASGI app. Point it at a different server with
`TEST_DATABASE_URL=postgresql+asyncpg://...`.

Quality gates:

```bash
uv run ruff check app tests scripts
uv run ruff format --check app tests scripts
uv run mypy
```

## API contract

`openapi.json` is committed. Regenerate it after changing routes or schemas:

```bash
uv run python -m scripts.export_openapi
```

CI fails when the generated file differs from the committed one.

Endpoints today:

| Method | Path | Notes |
| :--- | :--- | :--- |
| `GET` | `/healthz` | Liveness; includes app version |
| `GET` | `/readyz` | Readiness; checks the database |
| `GET` | `/api/v1/me` | Authenticated profile (role from `profiles`) |
| `GET` | `/api/v1/admin/whoami` | Admin-only guard proof |
| `POST` | `/api/v1/resumes` | Upload a text-based PDF (multipart `file`) |
| `POST` | `/api/v1/resumes/scratch` | Create a résumé from typed text |
| `GET` | `/api/v1/resumes` | List the caller's résumés |
| `GET` | `/api/v1/resumes/{id}` | Read one résumé |
| `PATCH` | `/api/v1/resumes/{id}` | Edit text or structured JSON |
| `POST` | `/api/v1/resumes/{id}/scan` | Readability + section + JD-match scan |
| `GET` | `/api/v1/resumes/{id}/scans/latest` | Most recent scan |
| `POST` | `/api/v1/resumes/{id}/export` | Build an ATS-friendly PDF |
| `GET` | `/api/v1/resumes/{id}/exports/{export_id}/download` | Re-download a previous export |
| `POST` | `/api/v1/payments/orders` | Create a test-mode Razorpay order |
| `GET` | `/api/v1/payments/orders/{id}` | Read one order |
| `POST` | `/api/v1/payments/verify` | Verify the checkout signature |
| `POST` | `/api/v1/payments/webhook` | HMAC-verified Razorpay webhook |

### Résumé flow

1. Upload a **text-based** PDF or create a scratch résumé. Image-only PDFs are
   rejected with `unreadable_pdf`; OCR is out of scope for Release 1.
2. `scan` returns readability, detected/missing sections, and JD keyword match.
   The score is labelled `estimate` on purpose and is never presented as a real
   ATS verdict.
3. `export` renders a single-column PDF and spends the one free export. The
   allowance is keyed to `export_allowances`, so re-downloading the **same**
   résumé costs nothing; a different résumé returns `409
   allowance_exhausted`.

Downloads are served by the API (`signed_url` is `null` for local storage), so
`download_url` points at the authenticated download route. On Supabase the
response carries a short-lived signed URL instead.

### Payments

Without `RAZORPAY_KEY_ID`/`RAZORPAY_KEY_SECRET` the order endpoint returns
`stub: true` plus a `stub_...` order id so the frontend can build checkout
locally. With keys set, orders are created against the Razorpay test API and
`/verify` checks the `order_id|payment_id` HMAC. Webhooks are insert-first on
`payment_events.razorpay_event_id`, so replays answer `{"status": "duplicate"}`.

Every error uses one envelope:

```json
{
  "error": {
    "code": "forbidden",
    "message": "You do not have access to this resource",
    "details": {},
    "request_id": "req_..."
  }
}
```

Send `X-Request-ID` to correlate logs; the API echoes it back.

## Smoke test

With the API running locally:

```bash
uv run python scripts/smoke.py --base-url http://127.0.0.1:8000
```

## Environment variables

| Variable | Required | Purpose |
| :--- | :--- | :--- |
| `APP_ENV` | no | `local`, `test`, `staging`, `production` |
| `DATABASE_URL` | yes | Runtime connection string (pooled on Supabase) |
| `DATABASE_DIRECT_URL` | no | Direct connection for migrations/jobs |
| `SUPABASE_URL` | prod | Enables JWKS verification; required outside local |
| `SUPABASE_JWT_SECRET` | local/test | HS256 fallback for local tokens |
| `SUPABASE_ANON_KEY` | no | Frontend-facing public key |
| `SUPABASE_SERVICE_ROLE_KEY` | no | Server-only Supabase admin calls |
| `API_CORS_ORIGINS` | no | Comma-separated allowed origins |
| `STORAGE_BACKEND` | no | `local` (default) or `supabase` |
| `STORAGE_LOCAL_ROOT` | no | Directory for `local` storage (default `.localdb/storage`) |
| `STORAGE_BUCKET_RESUMES` | no | Private résumé bucket name |
| `SIGNED_URL_TTL_SECONDS` | no | Signed-URL lifetime for Supabase downloads |
| `MAX_UPLOAD_BYTES` | no | Upload ceiling (default 5 MB) |
| `EXPORT_ALLOWANCE_FREE` | no | Free exports per student (default 1) |
| `RAZORPAY_KEY_ID` | no | Enables real test-mode orders when set |
| `RAZORPAY_KEY_SECRET` | no | Checkout signature secret |
| `RAZORPAY_WEBHOOK_SECRET` | no | Webhook HMAC secret |
| `RAZORPAY_AMOUNT_PAISE` | no | Price in paise (default 49900 = ₹499) |
| `SLOT_HOLD_MINUTES` | no | Booking hold window (default 10) |
| `LOG_LEVEL` | no | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

Configuration fails fast: staging/production require `SUPABASE_URL`,
`STORAGE_BACKEND=supabase`, and `SUPABASE_SERVICE_ROLE_KEY`; every non-test
environment requires `DATABASE_URL`.

## Layout

```text
services/api/
├── app/
│   ├── api/            # dependencies (auth/role guards) and v1 routes
│   ├── core/           # config, logging, errors, middleware, pagination, security
│   ├── db/             # async engine/session and typed models
│   ├── schemas/        # request/response models and shared envelopes
│   ├── services/       # storage, PDF extraction, ATS scan, PDF export, Razorpay
│   ├── factory.py      # app assembly (middleware, routers, lifespan)
│   └── main.py         # uvicorn entrypoint
├── scripts/            # local DB lifecycle, seed, OpenAPI export, smoke test
├── tests/              # unit + integration suite and the local auth shim
├── Dockerfile
└── pyproject.toml
```

## Database rules

- Schema lives in `supabase/migrations/*.sql`. The API never calls
  `create_all()`.
- Migrations are append-only. Fix forward with a new numbered file.
- RLS is deny-all; the service role bypasses it and FastAPI enforces
  authorization. See [ADR 0002](../../docs/adr/0002-rls-deny-all-api-authz.md).
- Roles live in `profiles.role`, never in JWT `user_metadata`.
- Booking and slot races are decided by PostgreSQL constraints (exclusion
  constraints and partial unique indexes), not application locks.

## Deployment

`render.yaml` at the repo root builds this Dockerfile and health-checks
`/healthz`. Set the Supabase and CORS variables as Render secrets. Migrations
are applied out-of-band with `dev_db.py migrate --database-url ...` against the
direct (non-pooled) Supabase connection.
