# 0004 — Append-only entitlement ledger

- Status: Accepted
- Date: 2026-12-06

## Context

A student can earn an interview credit from three places: a Razorpay payment, a
college-sponsored seat, and an unsuccessful-first-attempt retry. Webhooks and
retries are at-least-once, so granting credit must be idempotent. Reporting and
disputes also need to know where each credit came from.

## Decision

Use one `entitlements` ledger rather than counters on `profiles`:

- `source entitlement_source` — `payment`, `sponsored_seat`, or `retry`.
- `source_ref_id uuid` — the order, seat, or attempt that created it.
- `UNIQUE (source, source_ref_id)` makes a replayed webhook or retry a no-op.
- `status` moves `available → consumed → revoked`; `consumed_booking_id`
  records the booking that used it.
- Money is stored as `amount_paise integer` with `currency = 'INR'`; no floats.

Credits are inserted in the same transaction that records the payment event or
seat claim.

## Consequences

- Replaying a webhook cannot double-credit a student.
- Refunds/revocations are status changes with an audit trail, not deletes.
- Availability is `count(*) WHERE student_id = ? AND status = 'available'`;
  an index on `(student_id, status)` supports it.
- The same `source_ref_id` may appear under different sources, which is
  intentional (a seat and a payment are different grants).

## Alternatives considered

- **Integer balance on `profiles`**: no provenance, easy to double-apply, and
  hard to reconcile against Razorpay.
- **Unique on `source_ref_id` alone**: blocks legitimate multi-source grants.
