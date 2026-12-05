# 0003 — Supabase Auth, JWKS verification, roles in `profiles`

- Status: Accepted
- Date: 2026-12-06

## Context

Supabase Auth issues access tokens. Newer projects sign them asymmetrically and
publish a JWKS endpoint; older/local setups use a shared HS256 secret. The API
needs one verification path for both, and it must not trust client-editable
metadata for roles.

## Decision

- Verify tokens in `app/core/security.py`.
- If the token header is asymmetric (`RS*`, `ES*`), fetch the signing key from
  `${SUPABASE_URL}/auth/v1/.well-known/jwks.json` (cached, 5-minute lifespan).
  JWKS outages return `503 auth_unavailable`, not `401`.
- If the header is `HS256`, verify with `SUPABASE_JWT_SECRET`; intended for
  local development and tests.
- Always decode with `audience="authenticated"`, `leeway=30`, and require
  `exp`, `sub`, and `aud`.
- Load role, email, name, and college scope from `profiles` on every request.
  Never read `user_metadata` or a token `role` claim for authorization.

## Consequences

- Local development works without a Supabase project.
- A forged `role` claim cannot escalate privileges; a test covers this.
- Every authenticated request performs one profile lookup by primary key.
- Disabling legacy JWT signing in Supabase is safe once local tokens are no
  longer used in deployed environments.

## Alternatives considered

- **JWT `role`/`app_metadata` claims as the role source**: requires token refresh
  after role changes and risks trusting the wrong claim.
- **Session introspection call to Supabase per request**: adds latency and a
  hard dependency on Supabase availability.
