# 0002 — Deny-all RLS with API-enforced authorization

- Status: Accepted
- Date: 2026-12-06

## Context

Clients never talk to Postgres directly; they call FastAPI. Supabase exposes a
public anon key, and a leaked key must not become a data breach. At the same
time, authorization rules are role- and scope-based (student owns row,
interviewer owns slot, college sees only its cohort) and are easier to test in
application code.

## Decision

- Enable row-level security on every `public` table with **no permissive
  policies**. This is the safety net.
- Revoke table/sequence/function privileges from `anon` and `authenticated`
  where those Supabase roles exist.
- The API connects with a role that bypasses RLS (owner/service role) and
  enforces authorization in FastAPI dependencies: `get_current_user`,
  `require_roles(...)`, and `require_college_scope(...)`.

## Consequences

- A leaked anon key yields no rows.
- Every new table must be included in the deny-all migration pattern; tests
  assert that all public tables have RLS enabled.
- Authorization bugs are application bugs. Integration tests must cover each
  role/scope boundary.
- The service role key is a production secret and must never reach the browser.

## Alternatives considered

- **Per-user RLS policies**: duplicates authorization logic in SQL and Python,
  makes college/admin scopes awkward, and slows iteration.
- **RLS with JWT claims**: relies on token claims staying in sync with the
  profile, which is exactly the failure mode this design avoids.
