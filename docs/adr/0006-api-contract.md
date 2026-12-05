# 0006 — API contract: one error envelope, request IDs, cursors

- Status: Accepted
- Date: 2026-12-06

## Context

Four clients (student, interviewer, admin, college) and a QA suite consume the
API. Inconsistent error shapes, missing correlation IDs, and offset pagination
on rapidly changing tables cause frontend special cases and flaky tests.

## Decision

- **Errors** always return
  `{"error": {"code", "message", "details", "request_id"}}`.
  Validation failures use code `validation_error` with
  `details.fields[] = {loc, msg, type}`. Domain errors use stable snake_case
  codes (`unauthorized`, `forbidden`, `not_found`, `profile_missing`, ...).
- **Request IDs**: accept `X-Request-ID` or generate `req_<uuid4>`, bind it to
  structured logs, echo it in every response, and include it in error bodies.
- **Pagination**: list endpoints use an opaque, URL-safe cursor encoding
  `(created_at, id)`; responses are `{items, next_cursor}`. Cursors require
  timezone-aware timestamps and fail closed on malformed input.
- **Docs**: `openapi.json` is committed and CI fails on drift.
- **CORS**: explicit origins only; `Authorization`, `Content-Type`,
  `Idempotency-Key`, and `X-Request-ID` are allowed headers.

## Consequences

- Frontend error handling is one code path across all portals.
- Logs, error bodies, and client bug reports share a correlation key.
- Cursor pagination stays stable under inserts/deletes and matches the
  `(created_at, id)` indexes used by feed-style endpoints.
- Any new error code must be documented; ad-hoc `detail` strings are avoided.

## Alternatives considered

- **FastAPI's default `{"detail": ...}`**: different shape for validation vs.
  HTTP errors and no request ID.
- **Offset pagination**: skips/duplicates rows when new records arrive.
