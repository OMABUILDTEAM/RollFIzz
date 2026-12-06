-- 0007: interviewer slots, bookings, attempts
CREATE TABLE slots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interviewer_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    start_at_utc timestamptz NOT NULL,
    end_at_utc timestamptz NOT NULL,
    status slot_status NOT NULL DEFAULT 'open',
    hold_expires_at timestamptz,
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT slots_time_order CHECK (end_at_utc > start_at_utc),
    CONSTRAINT slots_no_overlap EXCLUDE USING gist (
        interviewer_id WITH =,
        tstzrange(start_at_utc, end_at_utc, '[)') WITH &&
    )
);

CREATE INDEX slots_start_idx ON slots (start_at_utc, status);
CREATE INDEX slots_interviewer_idx ON slots (interviewer_id, start_at_utc);

CREATE TRIGGER slots_set_updated_at
BEFORE UPDATE ON slots
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE bookings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slot_id uuid NOT NULL REFERENCES slots (id) ON DELETE RESTRICT,
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE RESTRICT,
    entitlement_id uuid REFERENCES entitlements (id) ON DELETE SET NULL,
    seat_id uuid REFERENCES seats (id) ON DELETE SET NULL,
    status booking_status NOT NULL DEFAULT 'held',
    hold_expires_at timestamptz,
    start_at_utc timestamptz NOT NULL,
    end_at_utc timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bookings_time_order CHECK (end_at_utc > start_at_utc),
    CONSTRAINT bookings_entitlement_required CHECK (
        status NOT IN ('confirmed', 'completed') OR entitlement_id IS NOT NULL
    )
);

-- One active booking per slot: the database, not application code, decides the winner.
CREATE UNIQUE INDEX bookings_active_slot_uidx
ON bookings (slot_id)
WHERE status IN ('held', 'pending_payment', 'confirmed');

-- One student cannot hold/confirm two overlapping interviews.
ALTER TABLE bookings
ADD CONSTRAINT bookings_no_student_overlap EXCLUDE USING gist (
    student_id WITH =,
    tstzrange(start_at_utc, end_at_utc, '[)') WITH &&
)
WHERE (status IN ('held', 'pending_payment', 'confirmed'));

CREATE INDEX bookings_student_idx ON bookings (student_id, start_at_utc DESC);
CREATE INDEX bookings_status_idx ON bookings (status, hold_expires_at);

CREATE TRIGGER bookings_set_updated_at
BEFORE UPDATE ON bookings
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Added after bookings exists; avoids a circular FK at table-creation time.
ALTER TABLE entitlements
ADD CONSTRAINT entitlements_consumed_booking_fk
FOREIGN KEY (consumed_booking_id) REFERENCES bookings (id) ON DELETE SET NULL;

CREATE TABLE attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    attempt_number smallint NOT NULL CHECK (attempt_number IN (1, 2)),
    outcome attempt_outcome NOT NULL DEFAULT 'pending',
    retry_unlocked boolean NOT NULL DEFAULT false,
    started_at timestamptz,
    ended_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (booking_id, attempt_number)
);

CREATE INDEX attempts_booking_idx ON attempts (booking_id);
CREATE INDEX attempts_outcome_idx ON attempts (outcome);

CREATE TRIGGER attempts_set_updated_at
BEFORE UPDATE ON attempts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
