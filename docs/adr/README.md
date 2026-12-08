# Architecture Decision Records

Short, numbered records of decisions that shape the RoleFizz backend.

| ADR | Decision |
| :--- | :--- |
| [0001](0001-sql-first-migrations.md) | SQL-first Supabase migrations instead of Alembic |
| [0002](0002-rls-deny-all-api-authz.md) | Deny-all RLS with authorization enforced in FastAPI |
| [0003](0003-supabase-auth-and-roles.md) | Supabase Auth via JWKS, HS256 for local, roles in `profiles` |
| [0004](0004-entitlement-ledger.md) | Append-only entitlement ledger with idempotent sources |
| [0005](0005-database-enforced-concurrency.md) | Concurrency decided by database constraints |
| [0006](0006-api-contract.md) | One error envelope, request IDs, cursor pagination |
| [0007](0007-resume-extraction-and-scan.md) | Text-extraction-first résumé pipeline, decomposed scan |
| [0008](0008-export-allowance-and-entitlements.md) | Free export allowance is a locked database fact |
| [0009](0009-razorpay-test-mode-and-webhooks.md) | Razorpay test mode behind one adapter, idempotent webhooks |

Add a new record for decisions that change module boundaries, data ownership,
authentication/authorization, money, or public API shape. Do not rewrite an
accepted ADR; supersede it with a new number.
