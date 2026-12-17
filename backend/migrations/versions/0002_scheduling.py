"""Doctors, rooms, working hours, time off and appointments.

Double booking is prevented by exclusion constraints, so it holds under any concurrency.
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ["doctors", "rooms", "doctor_schedules", "doctor_time_off", "appointments",
          "appointment_history"]

NEW_PERMISSIONS = {
    "appointments.view": ["owner", "admin", "receptionist", "dentist", "assistant", "cashier"],
    "appointments.manage": ["owner", "admin", "receptionist", "dentist"],
    "schedule.manage": ["owner", "admin"],
}

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE doctors (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  user_id uuid NOT NULL,
  specialty varchar(100),
  default_duration_min integer NOT NULL DEFAULT 30
    CHECK (default_duration_min BETWEEN 5 AND 480),
  buffer_min integer NOT NULL DEFAULT 0 CHECK (buffer_min BETWEEN 0 AND 120),
  is_active boolean NOT NULL DEFAULT true,
  UNIQUE (clinic_id, id),
  UNIQUE (user_id),
  FOREIGN KEY (clinic_id, user_id) REFERENCES users (clinic_id, id)
);

CREATE TABLE rooms (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  branch_id uuid NOT NULL,
  name varchar(100) NOT NULL,
  is_active boolean NOT NULL DEFAULT true,
  UNIQUE (clinic_id, id),
  UNIQUE (clinic_id, branch_id, id),
  UNIQUE (branch_id, name),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE TABLE doctor_schedules (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  doctor_id uuid NOT NULL,
  branch_id uuid NOT NULL,
  weekday integer NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  start_time time NOT NULL,
  end_time time NOT NULL,
  CHECK (end_time > start_time),
  FOREIGN KEY (clinic_id, doctor_id) REFERENCES doctors (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);
CREATE INDEX doctor_schedules_doctor ON doctor_schedules (doctor_id, weekday);

CREATE TABLE doctor_time_off (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  doctor_id uuid NOT NULL,
  starts_at timestamptz NOT NULL,
  ends_at timestamptz NOT NULL,
  reason varchar(200),
  cancelled_at timestamptz,
  CHECK (ends_at > starts_at),
  FOREIGN KEY (clinic_id, doctor_id) REFERENCES doctors (clinic_id, id)
);
CREATE INDEX doctor_time_off_doctor ON doctor_time_off (doctor_id, starts_at);

CREATE TABLE appointments (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  branch_id uuid NOT NULL,
  patient_id uuid NOT NULL,
  doctor_id uuid NOT NULL,
  room_id uuid,
  starts_at timestamptz NOT NULL,
  ends_at timestamptz NOT NULL,
  blocked_until timestamptz NOT NULL,
  status varchar(16) NOT NULL DEFAULT 'scheduled' CHECK (status IN
    ('scheduled','confirmed','arrived','in_progress','completed','cancelled','no_show')),
  note varchar(500),
  cancel_reason varchar(500),
  version integer NOT NULL DEFAULT 1,
  created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (ends_at > starts_at AND blocked_until >= ends_at),
  CHECK (status <> 'cancelled' OR cancel_reason IS NOT NULL),
  UNIQUE (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, doctor_id) REFERENCES doctors (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id, room_id) REFERENCES rooms (clinic_id, branch_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id),
  CONSTRAINT appointments_doctor_overlap EXCLUDE USING gist
    (doctor_id WITH =, tstzrange(starts_at, blocked_until) WITH &&)
    WHERE (status NOT IN ('cancelled','no_show')),
  CONSTRAINT appointments_room_overlap EXCLUDE USING gist
    (room_id WITH =, tstzrange(starts_at, ends_at) WITH &&)
    WHERE (room_id IS NOT NULL AND status NOT IN ('cancelled','no_show')),
  CONSTRAINT appointments_patient_overlap EXCLUDE USING gist
    (patient_id WITH =, tstzrange(starts_at, ends_at) WITH &&)
    WHERE (status NOT IN ('cancelled','no_show'))
);
CREATE INDEX appointments_time ON appointments (clinic_id, starts_at);
CREATE INDEX appointments_patient ON appointments (clinic_id, patient_id, starts_at);

CREATE TABLE appointment_history (
  id uuid PRIMARY KEY,
  clinic_id uuid NOT NULL,
  appointment_id uuid NOT NULL,
  status varchar(16) NOT NULL,
  starts_at timestamptz NOT NULL,
  reason varchar(500),
  user_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, appointment_id) REFERENCES appointments (clinic_id, id),
  FOREIGN KEY (clinic_id, user_id) REFERENCES users (clinic_id, id)
);
CREATE INDEX appointment_history_appointment ON appointment_history (appointment_id, created_at);

GRANT SELECT, INSERT, UPDATE ON doctors, rooms, doctor_time_off, appointments TO medflow_app;
GRANT SELECT, INSERT, DELETE ON doctor_schedules TO medflow_app;
GRANT SELECT, INSERT ON appointment_history TO medflow_app;
"""


def upgrade() -> None:
    op.execute(SCHEMA)
    current = "NULLIF(current_setting('app.clinic_id', true), '')::uuid"
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} TO medflow_app "
                   f"USING (clinic_id = {current}) WITH CHECK (clinic_id = {current})")
    # Existing clinics get the new permissions on their default roles.
    for code, roles in NEW_PERMISSIONS.items():
        op.execute(f"INSERT INTO permissions (code) VALUES ('{code}')")
        names = ", ".join(f"'{r}'" for r in roles)
        op.execute("INSERT INTO role_permissions (clinic_id, role_id, permission_code) "
                   f"SELECT clinic_id, id, '{code}' FROM roles WHERE code IN ({names})")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE {table}")
    codes = ", ".join(f"'{c}'" for c in NEW_PERMISSIONS)
    op.execute(f"DELETE FROM role_permissions WHERE permission_code IN ({codes})")
    op.execute(f"DELETE FROM permissions WHERE code IN ({codes})")
