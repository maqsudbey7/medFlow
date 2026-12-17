"""Tenancy, identity, RBAC, audit and patients.

Runs as medflow_owner. The API connects as medflow_app, which is subject to row level
security; the owner is not (used only by migrations, the CLI and the two auth lookups).
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

PERMISSIONS = [
    "dashboard.view", "patients.view", "patients.create", "patients.edit", "patients.archive",
    "medical.view", "medical.edit", "branches.view", "branches.manage", "users.view",
    "users.manage", "roles.manage", "audit.view",
]

TENANT_TABLES = [
    "branches", "users", "roles", "role_permissions", "user_roles",
    "sessions", "audit_logs", "patients", "patient_allergies",
]

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE clinics (
  id uuid PRIMARY KEY,
  name varchar(200) NOT NULL,
  timezone varchar(64) NOT NULL DEFAULT 'Asia/Tashkent',
  currency char(3) NOT NULL DEFAULT 'UZS',
  is_active boolean NOT NULL DEFAULT true,
  next_card_number integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE branches (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL REFERENCES clinics(id),
  name varchar(200) NOT NULL,
  address varchar(500),
  phone varchar(16),
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (clinic_id, id),
  UNIQUE (clinic_id, name)
);

CREATE TABLE users (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL REFERENCES clinics(id),
  email varchar(254) NOT NULL CHECK (email = lower(email)),
  full_name varchar(200) NOT NULL,
  password_hash text NOT NULL,
  must_change_password boolean NOT NULL DEFAULT true,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (clinic_id, id),
  UNIQUE (email)
);

CREATE TABLE permissions (code varchar(64) PRIMARY KEY);

CREATE TABLE roles (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL REFERENCES clinics(id),
  code varchar(64) NOT NULL,
  name_uz varchar(100) NOT NULL,
  name_ru varchar(100) NOT NULL,
  UNIQUE (clinic_id, id),
  UNIQUE (clinic_id, code)
);

CREATE TABLE role_permissions (
  clinic_id uuid NOT NULL,
  role_id uuid NOT NULL,
  permission_code varchar(64) NOT NULL REFERENCES permissions(code),
  PRIMARY KEY (role_id, permission_code),
  FOREIGN KEY (clinic_id, role_id) REFERENCES roles (clinic_id, id)
);

CREATE TABLE user_roles (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  user_id uuid NOT NULL,
  role_id uuid NOT NULL,
  branch_id uuid,
  FOREIGN KEY (clinic_id, user_id) REFERENCES users (clinic_id, id),
  FOREIGN KEY (clinic_id, role_id) REFERENCES roles (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  UNIQUE NULLS NOT DISTINCT (user_id, role_id, branch_id)
);

CREATE TABLE sessions (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  user_id uuid NOT NULL,
  token_hash char(64) NOT NULL UNIQUE,
  csrf_token varchar(64) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  FOREIGN KEY (clinic_id, user_id) REFERENCES users (clinic_id, id)
);
CREATE INDEX sessions_user ON sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE login_attempts (
  id bigserial PRIMARY KEY,
  email varchar(254) NOT NULL,
  ip varchar(64) NOT NULL,
  succeeded boolean NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX login_attempts_email ON login_attempts (email, ip, created_at);
CREATE INDEX login_attempts_ip ON login_attempts (ip, created_at);

CREATE TABLE audit_logs (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL REFERENCES clinics(id),
  user_id uuid,
  action varchar(64) NOT NULL,
  entity_type varchar(64) NOT NULL,
  entity_id uuid,
  details jsonb NOT NULL DEFAULT '{}',
  ip varchar(64),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (clinic_id, user_id) REFERENCES users (clinic_id, id)
);
CREATE INDEX audit_logs_clinic_time ON audit_logs (clinic_id, created_at DESC);

CREATE TABLE patients (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL REFERENCES clinics(id),
  branch_id uuid NOT NULL,
  card_number integer NOT NULL,
  last_name varchar(100) NOT NULL,
  first_name varchar(100) NOT NULL,
  middle_name varchar(100),
  birth_date date CHECK (birth_date >= DATE '1900-01-01'),
  gender varchar(6) CHECK (gender IN ('male', 'female')),
  phone varchar(16) NOT NULL,
  address varchar(500),
  emergency_contact_name varchar(200),
  emergency_contact_phone varchar(16),
  archived_at timestamptz,
  version integer NOT NULL DEFAULT 1,
  created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (clinic_id, id),
  UNIQUE (clinic_id, card_number),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX patients_list ON patients (clinic_id, last_name, first_name) WHERE archived_at IS NULL;
CREATE INDEX patients_phone ON patients (clinic_id, phone);
CREATE INDEX patients_name_trgm ON patients
  USING gin ((last_name || ' ' || first_name) gin_trgm_ops);

CREATE TABLE patient_allergies (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  patient_id uuid NOT NULL,
  substance varchar(200) NOT NULL,
  reaction varchar(500),
  created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  retracted_at timestamptz,
  retracted_by uuid,
  retraction_reason varchar(500),
  CHECK ((retracted_at IS NULL) = (retracted_by IS NULL)),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id),
  FOREIGN KEY (clinic_id, retracted_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX patient_allergies_patient ON patient_allergies (clinic_id, patient_id);

-- Login and session resolution happen before the tenant is known.
CREATE FUNCTION auth_lookup_user(p_email text)
RETURNS TABLE (user_id uuid, clinic_id uuid, password_hash text, active boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT u.id, u.clinic_id, u.password_hash, u.is_active AND c.is_active
  FROM users u JOIN clinics c ON c.id = u.clinic_id WHERE u.email = p_email
$$;

CREATE FUNCTION auth_lookup_session(p_token_hash text)
RETURNS TABLE (session_id uuid, clinic_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
  SELECT s.id, s.clinic_id FROM sessions s WHERE s.token_hash = p_token_hash
$$;

REVOKE ALL ON FUNCTION auth_lookup_user(text), auth_lookup_session(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION auth_lookup_user(text), auth_lookup_session(text) TO medflow_app;

-- Least privilege: no DELETE on history, audit log is append-only.
GRANT USAGE ON SCHEMA public TO medflow_app;
GRANT SELECT ON permissions TO medflow_app;
GRANT SELECT, UPDATE ON clinics TO medflow_app;
GRANT SELECT, INSERT, UPDATE ON branches, users, sessions, patients, patient_allergies TO medflow_app;
GRANT SELECT ON roles TO medflow_app;
GRANT SELECT, INSERT, DELETE ON role_permissions, user_roles TO medflow_app;
GRANT SELECT, INSERT ON audit_logs, login_attempts TO medflow_app;
GRANT USAGE ON SEQUENCE login_attempts_id_seq TO medflow_app;
"""


def upgrade() -> None:
    op.execute(SCHEMA)
    for code in PERMISSIONS:
        op.execute(f"INSERT INTO permissions (code) VALUES ('{code}')")
    current = "NULLIF(current_setting('app.clinic_id', true), '')::uuid"
    for table, column in [("clinics", "id"), *((t, "clinic_id") for t in TENANT_TABLES)]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} TO medflow_app "
            f"USING ({column} = {current}) WITH CHECK ({column} = {current})"
        )


def downgrade() -> None:
    op.execute("DROP FUNCTION auth_lookup_user(text), auth_lookup_session(text)")
    for table in [
        "patient_allergies", "patients", "audit_logs", "login_attempts", "sessions",
        "user_roles", "role_permissions", "roles", "permissions", "users", "branches", "clinics",
    ]:
        op.execute(f"DROP TABLE {table}")
