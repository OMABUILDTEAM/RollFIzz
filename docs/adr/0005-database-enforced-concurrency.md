# 0005 — Concurrency decided by database constraints

- Status: Accepted
- Date: 2026-12-06

## Context

Two students can click the same interview slot at the same moment. A booking
hold can expire while a payment webhook lands. An interviewer's availability
must never overlap itself. Application-level `SELECT`-then-`INSERT` checks race
under load and are hard to prove correct.

## Decision

Make PostgreSQL the arbiter:

- `slots_no_overlap`: `EXCLUDE USING gist (interviewer_id WITH =,
  tstzrange(start_at_utc, end_at_utc, '[)') WITH &&)` (requires `btree_gist`).
- `bookings_active_slot_uidx`: partial unique index on `slot_id` where status is
  `held`, `pending_payment`, or `confirmed`.
- `bookings_no_student_overlap`: exclusion constraint preventing one student
  from holding two overlapping interviews.
- `seats_claim_consistency`, `orders` amount/currency checks, `attempts`
  attempt-number check, and enum types for every state machine.
- Writes use short transactions and translate constraint violations into the
  API's `409`/`422` error envelope.

## Consequences

- The second concurrent writer loses deterministically with a database error.
- Tests must exercise the constraints directly (done in
  `tests/test_schema_constraints.py`).
- Portable Postgres builds must include contrib (`btree_gist`); the repo's
  `.localdb` binaries do.
- Schema changes to booking states must update the partial index predicate.

## Alternatives considered

- **Redis locks**: another dependency, expires incorrectly, and does not protect
  against manual SQL or a second API instance.
- **Advisory locks in app code**: correct only if every writer remembers to take
  the lock, and hard to test.
- **Optimistic version checks on slots**: still requires a transaction and does
  not prevent overlapping inserts.
