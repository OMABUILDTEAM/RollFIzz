-- 0006: orders, webhook events, entitlement ledger, idempotency keys
CREATE TABLE orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE RESTRICT,
    amount_paise integer NOT NULL CHECK (amount_paise > 0),
    currency text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    razorpay_order_id text UNIQUE,
    receipt text,
    status order_status NOT NULL DEFAULT 'pending',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX orders_student_idx ON orders (student_id, created_at DESC);

CREATE TRIGGER orders_set_updated_at
BEFORE UPDATE ON orders
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE payment_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    razorpay_event_id text NOT NULL UNIQUE,
    event_type text NOT NULL,
    order_id uuid REFERENCES orders (id) ON DELETE SET NULL,
    payload jsonb NOT NULL,
    signature_verified boolean NOT NULL DEFAULT false,
    processed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX payment_events_order_idx ON payment_events (order_id);

CREATE TABLE entitlements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    source entitlement_source NOT NULL,
    source_ref_id uuid NOT NULL,
    status entitlement_status NOT NULL DEFAULT 'available',
    consumed_booking_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, source_ref_id)
);

CREATE INDEX entitlements_student_status_idx ON entitlements (student_id, status);

CREATE TABLE idempotency_keys (
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    key text NOT NULL,
    request_hash text NOT NULL,
    response_json jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (student_id, key)
);

CREATE INDEX idempotency_keys_expiry_idx ON idempotency_keys (expires_at);
