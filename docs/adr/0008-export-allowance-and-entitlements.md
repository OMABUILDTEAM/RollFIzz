# 0008 — Free export allowance is a database fact, not a UI rule

- Status: Accepted
- Date: 2026-12-09

## Context

The business model is one free export, then ₹499 per booking/export credit.
"If" a student still has a free export must be enforced where concurrent
requests cannot both spend it. A naive `SELECT` then `UPDATE` in the handler
lets two parallel clicks both pass the check.

## Decision

- `export_allowances` is keyed by `student_id` with
  `free_exports_remaining smallint CHECK (BETWEEN 0 AND 1)` and
  `first_resume_id`. The row is created on the student's first résumé.
- The export handler selects the allowance **`WITH FOR UPDATE`** inside the same
  transaction that writes the `export_events` row, so the check and the spend
  are atomic. A second concurrent request blocks, then observes the decremented
  value.
- The allowance is bound to `first_resume_id`. Exporting that same résumé again
  (or re-downloading any prior export) is free; a **different** résumé returns
  `409 allowance_exhausted`.
- A failed storage write records a `failed` `export_events` row and leaves the
  allowance untouched. The student is told the credit was not used.
- Re-downloads append an `audit_log` row (`resume.export.downloaded`) and never
  touch the allowance. The audit table rejects `UPDATE`/`DELETE` by trigger.

## Consequences

- Two tabs or a double-click cannot consume two credits; PostgreSQL decides.
- Re-download is free forever, which matches the promise "you can always get
  your file back" without needing a separate entitlement type.
- The check is per-résumé, not per-export: editing a résumé and re-exporting it
  still counts as the same free export. This is deliberate — otherwise the
  allowance becomes a free iteration loop.
- A paid export path will insert an `entitlements` row and read it in the same
  locked transaction; the shape is already in place.

## Alternatives considered

- **Advisory lock in the app**: works, but puts a correctness rule in Python
  where a future endpoint can forget it.
- **Count `export_events` rows**: cannot distinguish free from paid, and cannot
  express "re-download doesn't count".
- **Optimistic check without a lock**: loses to concurrent requests.
