-- 0011: private storage bucket (Supabase only)
-- Guarded so the migration also applies to the plain-Postgres test harness.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.schemata WHERE schema_name = 'storage'
    ) THEN
        INSERT INTO storage.buckets (id, name, public)
        VALUES ('resumes', 'resumes', false)
        ON CONFLICT (id) DO NOTHING;
    END IF;
END $$;
