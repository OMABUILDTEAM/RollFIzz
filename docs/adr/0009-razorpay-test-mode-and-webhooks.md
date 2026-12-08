# 0009 — Razorpay test mode behind one adapter, idempotent webhooks

- Status: Accepted
- Date: 2026-12-09

## Context

Payments must work in test mode for the prototype on real Razorpay test keys,
without blocking frontend work before those keys exist. Razorpay retries
webhooks, and a retried `payment.captured` must not double-credit an order or
create duplicate ledger rows.

## Decision

- **One adapter** (`app/services/razorpay.py`) owns order creation, the checkout
  signature (`HMAC-SHA256(order_id|payment_id)`), and the webhook HMAC. Handlers
  never inline crypto.
- **Test-mode stubs**: with no `RAZORPAY_KEY_ID`/`RAZORPAY_KEY_SECRET`, the order
  endpoint persists a local order with `razorpay_order_id = stub_<hex>` and
  returns `stub: true`. `/verify` and the webhook return `503
  payment_unavailable` rather than pretending to charge.
- **Amounts are integers in paise**, `currency = 'INR'` enforced by the schema.
  No floats anywhere in the money path.
- **Webhooks are insert-first.** `payment_events.razorpay_event_id` is `UNIQUE`;
  the handler looks up the event id, and a replay returns
  `{"status": "duplicate"}` with HTTP 200 so Razorpay stops retrying. The order
  is only transitioned on the first successful insert.
- **Signature verification is constant-time** (`hmac.compare_digest`), and a
  failure is a 400 without touching the order.
- Tests stub only the outbound HTTP call; signatures, webhooks, and the
  duplicate path run against real code and a real database.

## Consequences

- The frontend can build the full checkout UI today; flipping from stub to real
  checkout is a secrets change, not a code change.
- Webhook retries are safe by construction rather than by luck, and the ledger
  doubles as a replay log.
- Paise integers remove an entire class of rounding bugs.
- A webhook whose `order_id` is unknown is still recorded (nullable `order_id`)
  so nothing is silently dropped.

## Alternatives considered

- **Verify payments only via webhook**: the student's browser needs immediate
  confirmation; the checkout signature gives that without waiting.
- **Deduplicate by payload hash**: collides across legitimate distinct events.
- **Gateway-hosted checkout page**: less control over the UX and harder to test.
