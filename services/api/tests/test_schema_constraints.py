"""Database-level guarantees: constraints must reject bad states without the API."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import asyncpg
import pytest

from tests import helpers


@pytest.fixture
async def db(database: str) -> AsyncIterator[asyncpg.Connection]:
    conn = await asyncpg.connect(helpers.raw_database_url())
    transaction = conn.transaction()
    await transaction.start()
    try:
        yield conn
    finally:
        await transaction.rollback()
        await conn.close()


async def _create_order(conn: asyncpg.Connection, **overrides: object) -> None:
    values = {
        "student_id": helpers.STUDENT_ID,
        "amount_paise": 49900,
        "currency": "INR",
    }
    values.update(overrides)
    await conn.execute(
        """
        INSERT INTO orders (student_id, amount_paise, currency)
        VALUES ($1, $2, $3)
        """,
        values["student_id"],
        values["amount_paise"],
        values["currency"],
    )


async def test_commerce_defaults(db: asyncpg.Connection) -> None:
    await _create_order(db)
    row = await db.fetchrow(
        "SELECT status, currency, amount_paise FROM orders WHERE student_id = $1",
        helpers.STUDENT_ID,
    )
    assert row is not None
    assert row["status"] == "pending"
    assert row["currency"] == "INR"


async def test_order_rejects_non_positive_amount(db: asyncpg.Connection) -> None:
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await _create_order(db, amount_paise=0)


async def test_order_rejects_non_inr_currency(db: asyncpg.Connection) -> None:
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await _create_order(db, currency="USD")


async def test_entitlement_ledger_is_idempotent_per_source(
    db: asyncpg.Connection,
) -> None:
    reference = uuid4()
    await db.execute(
        """
        INSERT INTO entitlements (student_id, source, source_ref_id)
        VALUES ($1, 'payment', $2)
        """,
        helpers.STUDENT_ID,
        reference,
    )

    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        await db.execute(
            """
            INSERT INTO entitlements (student_id, source, source_ref_id)
            VALUES ($1, 'payment', $2)
            """,
            helpers.STUDENT_ID,
            reference,
        )


async def test_entitlement_allows_same_reference_for_other_sources(
    db: asyncpg.Connection,
) -> None:
    reference = uuid4()
    await db.execute(
        "INSERT INTO entitlements (student_id, source, source_ref_id) VALUES ($1, 'payment', $2)",
        helpers.STUDENT_ID,
        reference,
    )
    await db.execute(
        "INSERT INTO entitlements (student_id, source, source_ref_id) "
        "VALUES ($1, 'sponsored_seat', $2)",
        helpers.STUDENT_ID,
        reference,
    )

    count = await db.fetchval(
        "SELECT count(*) FROM entitlements WHERE source_ref_id = $1", reference
    )
    assert count == 2


async def test_seat_claim_consistency(db: asyncpg.Connection) -> None:
    cohort_id = await db.fetchval(
        """
        INSERT INTO cohorts (college_id, name)
        VALUES ($1, $2) RETURNING id
        """,
        helpers.COLLEGE_ID,
        f"Cohort {uuid4().hex[:8]}",
    )

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        # Savepoint keeps the outer transaction usable after the expected failure.
        async with db.transaction():
            await db.execute(
                """
                INSERT INTO seats (cohort_id, invite_code_hash, status, claimed_by_student_id)
                VALUES ($1, $2, 'claimed', NULL)
                """,
                cohort_id,
                uuid4().hex,
            )

    await db.execute(
        """
        INSERT INTO seats (cohort_id, invite_code_hash, status, claimed_by_student_id)
        VALUES ($1, $2, 'claimed', $3)
        """,
        cohort_id,
        uuid4().hex,
        helpers.STUDENT_ID,
    )


async def test_slot_requires_end_after_start(db: asyncpg.Connection) -> None:
    start = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await db.execute(
            """
            INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
            VALUES ($1, $2, $2)
            """,
            helpers.INTERVIEWER_ID,
            start,
        )


async def test_slot_cannot_overlap_for_same_interviewer(db: asyncpg.Connection) -> None:
    start = datetime(2026, 6, 2, 10, 0, tzinfo=UTC)
    await db.execute(
        """
        INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
        VALUES ($1, $2, $3)
        """,
        helpers.INTERVIEWER_ID,
        start,
        start + timedelta(minutes=30),
    )

    with pytest.raises(asyncpg.exceptions.ExclusionViolationError):
        await db.execute(
            """
            INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
            VALUES ($1, $2, $3)
            """,
            helpers.INTERVIEWER_ID,
            start + timedelta(minutes=15),
            start + timedelta(minutes=45),
        )


async def test_confirmed_booking_requires_entitlement(db: asyncpg.Connection) -> None:
    start = datetime(2026, 6, 3, 10, 0, tzinfo=UTC)
    slot_id = await db.fetchval(
        """
        INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
        VALUES ($1, $2, $3) RETURNING id
        """,
        helpers.INTERVIEWER_ID,
        start,
        start + timedelta(minutes=30),
    )

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await db.execute(
            """
            INSERT INTO bookings
                (slot_id, student_id, status, start_at_utc, end_at_utc)
            VALUES ($1, $2, 'confirmed', $3, $4)
            """,
            slot_id,
            helpers.STUDENT_ID,
            start,
            start + timedelta(minutes=30),
        )


async def test_one_active_booking_per_slot(db: asyncpg.Connection) -> None:
    start = datetime(2026, 6, 4, 10, 0, tzinfo=UTC)
    slot_id = await db.fetchval(
        """
        INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
        VALUES ($1, $2, $3) RETURNING id
        """,
        helpers.INTERVIEWER_ID,
        start,
        start + timedelta(minutes=30),
    )
    await db.execute(
        """
        INSERT INTO bookings
            (slot_id, student_id, status, start_at_utc, end_at_utc)
        VALUES ($1, $2, 'held', $3, $4)
        """,
        slot_id,
        helpers.STUDENT_ID,
        start,
        start + timedelta(minutes=30),
    )

    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        await db.execute(
            """
            INSERT INTO bookings
                (slot_id, student_id, status, start_at_utc, end_at_utc)
            VALUES ($1, $2, 'held', $3, $4)
            """,
            slot_id,
            helpers.INTERVIEWER_ID,
            start,
            start + timedelta(minutes=30),
        )


async def test_attempt_number_is_limited_to_two(db: asyncpg.Connection) -> None:
    start = datetime(2026, 6, 5, 10, 0, tzinfo=UTC)
    slot_id = await db.fetchval(
        """
        INSERT INTO slots (interviewer_id, start_at_utc, end_at_utc)
        VALUES ($1, $2, $3) RETURNING id
        """,
        helpers.INTERVIEWER_ID,
        start,
        start + timedelta(minutes=30),
    )
    booking_id = await db.fetchval(
        """
        INSERT INTO bookings
            (slot_id, student_id, status, start_at_utc, end_at_utc)
        VALUES ($1, $2, 'held', $3, $4) RETURNING id
        """,
        slot_id,
        helpers.STUDENT_ID,
        start,
        start + timedelta(minutes=30),
    )

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await db.execute(
            "INSERT INTO attempts (booking_id, attempt_number) VALUES ($1, 3)",
            booking_id,
        )


async def test_profile_role_is_an_enum(db: asyncpg.Connection) -> None:
    with pytest.raises(
        (asyncpg.exceptions.InvalidTextRepresentationError, asyncpg.exceptions.DataError)
    ):
        await db.execute(
            "UPDATE profiles SET role = 'superadmin' WHERE id = $1",
            helpers.STUDENT_ID,
        )


async def test_every_public_table_has_rls_enabled(db: asyncpg.Connection) -> None:
    rows = await db.fetch(
        """
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public' AND NOT rowsecurity
        """
    )

    assert [row["tablename"] for row in rows] == []


async def test_resume_export_allowance_is_capped(db: asyncpg.Connection) -> None:
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await db.execute(
            "UPDATE export_allowances SET free_exports_remaining = 2 WHERE student_id = $1",
            helpers.STUDENT_ID,
        )


async def test_duplicate_payment_webhook_is_rejected(db: asyncpg.Connection) -> None:
    event_id = f"evt_{uuid4().hex}"
    await db.execute(
        """
        INSERT INTO payment_events (razorpay_event_id, event_type, payload)
        VALUES ($1, 'payment.captured', '{}'::jsonb)
        """,
        event_id,
    )

    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        async with db.transaction():
            await db.execute(
                """
                INSERT INTO payment_events (razorpay_event_id, event_type, payload)
                VALUES ($1, 'payment.captured', '{}'::jsonb)
                """,
                event_id,
            )


async def test_audit_log_is_append_only(db: asyncpg.Connection) -> None:
    marker = f"schema-test-{uuid4()}"
    await db.execute("INSERT INTO audit_log (action, entity) VALUES ($1, 'order')", marker)

    with pytest.raises(asyncpg.exceptions.RaiseError, match="append-only"):
        async with db.transaction():
            await db.execute("UPDATE audit_log SET action = 'tampered' WHERE action = $1", marker)

    with pytest.raises(asyncpg.exceptions.RaiseError, match="append-only"):
        async with db.transaction():
            await db.execute("DELETE FROM audit_log WHERE action = $1", marker)

    # Other tests legitimately append audit rows, so count only our marker.
    count = await db.fetchval("SELECT count(*) FROM audit_log WHERE action = $1", marker)
    assert count == 1
