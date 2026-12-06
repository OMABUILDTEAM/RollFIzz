-- 0005: college cohorts and sponsored seats
CREATE TABLE cohorts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    college_id uuid NOT NULL REFERENCES colleges (id) ON DELETE CASCADE,
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (college_id, name)
);

CREATE INDEX cohorts_college_idx ON cohorts (college_id, created_at DESC);

CREATE TRIGGER cohorts_set_updated_at
BEFORE UPDATE ON cohorts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE seats (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    cohort_id uuid NOT NULL REFERENCES cohorts (id) ON DELETE CASCADE,
    invite_code_hash text NOT NULL UNIQUE,
    status seat_status NOT NULL DEFAULT 'available',
    claimed_by_student_id uuid REFERENCES profiles (id) ON DELETE SET NULL,
    claimed_at timestamptz,
    used_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT seats_claim_consistency CHECK (
        (status = 'available' AND claimed_by_student_id IS NULL)
        OR (status IN ('claimed', 'used') AND claimed_by_student_id IS NOT NULL)
        OR status = 'revoked'
    )
);

CREATE INDEX seats_cohort_status_idx ON seats (cohort_id, status);
CREATE INDEX seats_claimed_by_idx ON seats (claimed_by_student_id);

CREATE TRIGGER seats_set_updated_at
BEFORE UPDATE ON seats
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
