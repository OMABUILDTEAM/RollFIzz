-- 0004: resumes, scans, AI suggestions, export audit
CREATE TABLE resume_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    source_type resume_source NOT NULL,
    extracted_text text NOT NULL DEFAULT '',
    structured_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    pdf_storage_path text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX resume_versions_student_idx ON resume_versions (student_id, created_at DESC);

CREATE TRIGGER resume_versions_set_updated_at
BEFORE UPDATE ON resume_versions
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE export_allowances (
    student_id uuid PRIMARY KEY REFERENCES profiles (id) ON DELETE CASCADE,
    free_exports_remaining smallint NOT NULL DEFAULT 1
        CHECK (free_exports_remaining BETWEEN 0 AND 1),
    first_resume_id uuid REFERENCES resume_versions (id) ON DELETE SET NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER export_allowances_set_updated_at
BEFORE UPDATE ON export_allowances
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE resume_scans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id uuid NOT NULL REFERENCES resume_versions (id) ON DELETE CASCADE,
    jd_text text NOT NULL DEFAULT '',
    jd_hash text NOT NULL DEFAULT '',
    readability_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    sections_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    jd_match_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    estimated_score smallint CHECK (estimated_score BETWEEN 0 AND 100),
    engine_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX resume_scans_resume_idx ON resume_scans (resume_id, created_at DESC);

CREATE TABLE ai_suggestions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id uuid NOT NULL REFERENCES resume_versions (id) ON DELETE CASCADE,
    scan_id uuid REFERENCES resume_scans (id) ON DELETE SET NULL,
    model text NOT NULL,
    prompt_version text NOT NULL,
    suggestions_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    grounding_status text NOT NULL DEFAULT 'grounded'
        CHECK (grounding_status IN ('grounded', 'partially_grounded', 'rejected')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ai_suggestions_resume_idx ON ai_suggestions (resume_id, created_at DESC);

CREATE TABLE export_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id uuid NOT NULL REFERENCES resume_versions (id) ON DELETE CASCADE,
    student_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    status text NOT NULL CHECK (status IN ('succeeded', 'failed')),
    storage_path text,
    error_code text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX export_events_student_idx ON export_events (student_id, created_at DESC);
