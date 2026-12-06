-- 0002: colleges and profiles (role source of truth)
CREATE TABLE colleges (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    domain text UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER colleges_set_updated_at
BEFORE UPDATE ON colleges
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE profiles (
    id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    role user_role NOT NULL DEFAULT 'student',
    full_name text,
    email text NOT NULL,
    college_id uuid REFERENCES colleges (id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX profiles_role_idx ON profiles (role);
CREATE INDEX profiles_college_idx ON profiles (college_id);

CREATE TRIGGER profiles_set_updated_at
BEFORE UPDATE ON profiles
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Roles are set from app_metadata, which only the service role can write.
-- user_metadata is deliberately ignored because users can edit it.
CREATE OR REPLACE FUNCTION handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_role user_role := 'student';
    v_role_text text;
BEGIN
    v_role_text := NEW.raw_app_meta_data ->> 'role';

    IF v_role_text IN ('student', 'interviewer', 'admin', 'college') THEN
        v_role := v_role_text::user_role;
    END IF;

    INSERT INTO profiles (id, role, full_name, email)
    VALUES (
        NEW.id,
        v_role,
        COALESCE(NEW.raw_user_meta_data ->> 'full_name', NEW.raw_user_meta_data ->> 'name'),
        COALESCE(NEW.email, '')
    )
    ON CONFLICT (id) DO NOTHING;

    RETURN NEW;
END;
$$;

CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW EXECUTE FUNCTION handle_new_user();
