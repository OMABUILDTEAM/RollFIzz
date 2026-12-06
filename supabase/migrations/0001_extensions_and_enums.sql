-- 0001: extensions, enums, shared trigger function
-- btree_gist is required for the slot/booking exclusion constraints.
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- pg_trgm is optional for local embedded Postgres builds; the API does not require it.
DO $$
BEGIN
    BEGIN
        EXECUTE 'CREATE EXTENSION IF NOT EXISTS pg_trgm';
    EXCEPTION WHEN OTHERS THEN
        RAISE NOTICE 'pg_trgm unavailable in this Postgres build: %', SQLERRM;
    END;
END $$;

CREATE TYPE user_role AS ENUM ('student', 'interviewer', 'admin', 'college');
CREATE TYPE resume_source AS ENUM ('upload', 'scratch');
CREATE TYPE order_status AS ENUM ('pending', 'paid', 'failed', 'refunded');
CREATE TYPE entitlement_source AS ENUM ('payment', 'sponsored_seat', 'retry');
CREATE TYPE entitlement_status AS ENUM ('available', 'consumed', 'revoked');
CREATE TYPE slot_status AS ENUM ('open', 'held', 'booked', 'cancelled');
CREATE TYPE booking_status AS ENUM (
    'held', 'pending_payment', 'confirmed', 'completed', 'cancelled', 'no_show', 'rescheduled'
);
CREATE TYPE attempt_outcome AS ENUM ('pending', 'successful', 'unsuccessful', 'interrupted');
CREATE TYPE feedback_status AS ENUM ('awaiting_review', 'published');
CREATE TYPE seat_status AS ENUM ('available', 'claimed', 'used', 'revoked');
CREATE TYPE consent_kind AS ENUM ('no_recording');
CREATE TYPE outbox_status AS ENUM ('pending', 'sent', 'failed');

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;
