-- 0008: human-reviewed feedback, consent, technical events
-- There are deliberately no columns for gaze, noise, tab-switch penalties, or cheating scores.
CREATE TABLE feedback (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    attempt_id uuid NOT NULL UNIQUE REFERENCES attempts (id) ON DELETE CASCADE,
    interviewer_notes text,
    scorecard_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    ai_draft_text text,
    published_text text,
    exercises_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    status feedback_status NOT NULL DEFAULT 'awaiting_review',
    published_at timestamptz,
    published_by uuid REFERENCES profiles (id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT feedback_publish_consistency CHECK (
        status <> 'published'
        OR (published_at IS NOT NULL AND published_text IS NOT NULL)
    )
);

CREATE INDEX feedback_status_idx ON feedback (status, created_at);

CREATE TRIGGER feedback_set_updated_at
BEFORE UPDATE ON feedback
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE consent_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    kind consent_kind NOT NULL,
    version text NOT NULL,
    accepted_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (booking_id, user_id, kind, version)
);

CREATE INDEX consent_records_booking_idx ON consent_records (booking_id);

CREATE TABLE technical_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id) ON DELETE CASCADE,
    user_id uuid REFERENCES profiles (id) ON DELETE SET NULL,
    type text NOT NULL CHECK (
        type IN ('connection_lost', 'mic_muted', 'tab_hidden', 'device_error', 'reconnected')
    ),
    occurred_at timestamptz NOT NULL DEFAULT now(),
    metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    context_note text,
    resolution_status text NOT NULL DEFAULT 'open'
        CHECK (resolution_status IN ('open', 'reviewed', 'restored', 'dismissed')),
    resolved_by uuid REFERENCES profiles (id) ON DELETE SET NULL,
    resolved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX technical_events_booking_idx ON technical_events (booking_id, occurred_at DESC);
CREATE INDEX technical_events_status_idx ON technical_events (resolution_status, occurred_at DESC);
