"""Attachments, treatment details, branch prices, recurring visits, waitlist, compensation,
purchasing, follow-up outcomes, cash difference reasons and two-factor sign-in. Additive only."""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SCHEMA = """
ALTER TABLE treatment_items ADD COLUMN surfaces varchar(5) NOT NULL DEFAULT '',
  ADD COLUMN doctor_id uuid, ADD COLUMN duration_min integer;
ALTER TABLE tooth_records ADD COLUMN appointment_id uuid,
  ADD FOREIGN KEY (clinic_id, appointment_id) REFERENCES appointments (clinic_id, id);
ALTER TABLE cash_shifts ADD COLUMN difference_reason varchar(500);
ALTER TABLE appointments ADD COLUMN series_id uuid;
ALTER TABLE doctors ADD COLUMN salary numeric(14,2) NOT NULL DEFAULT 0 CHECK (salary >= 0),
  ADD COLUMN per_procedure numeric(14,2) NOT NULL DEFAULT 0 CHECK (per_procedure >= 0);
ALTER TABLE tasks ADD COLUMN category varchar(20) NOT NULL DEFAULT 'other',
  ADD COLUMN outcome varchar(500);
ALTER TABLE users ADD COLUMN totp_secret varchar(64),
  ADD COLUMN totp_enabled boolean NOT NULL DEFAULT false,
  ADD COLUMN recovery_hashes text[] NOT NULL DEFAULT '{}';

CREATE TABLE attachments (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  category varchar(10) NOT NULL CHECK (category IN ('xray','photo','document')),
  file_name varchar(200) NOT NULL, content_type varchar(40) NOT NULL,
  size integer NOT NULL, data bytea NOT NULL,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  archived_at timestamptz, archived_by uuid, archive_reason varchar(500),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX attachments_patient ON attachments (patient_id);

CREATE TABLE branch_prices (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, service_id uuid NOT NULL, branch_id uuid NOT NULL,
  price numeric(14,2) NOT NULL CHECK (price >= 0), valid_from date NOT NULL,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, service_id) REFERENCES services (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id)
);

CREATE TABLE waitlist (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  patient_id uuid NOT NULL, note varchar(500), from_date date NOT NULL,
  status varchar(8) NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','booked','removed')),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id)
);

CREATE TABLE suppliers (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL REFERENCES clinics(id),
  name varchar(200) NOT NULL, phone varchar(16), address varchar(500), tax_id varchar(20),
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, name)
);
CREATE TABLE purchase_orders (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  supplier_id uuid NOT NULL,
  status varchar(10) NOT NULL DEFAULT 'ordered'
    CHECK (status IN ('ordered','received','cancelled')),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  received_at timestamptz,
  UNIQUE (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, supplier_id) REFERENCES suppliers (clinic_id, id)
);
CREATE TABLE purchase_order_items (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, order_id uuid NOT NULL, item_id uuid NOT NULL,
  quantity numeric(12,3) NOT NULL CHECK (quantity > 0), unit_cost numeric(14,2) NOT NULL,
  FOREIGN KEY (clinic_id, order_id) REFERENCES purchase_orders (clinic_id, id),
  FOREIGN KEY (clinic_id, item_id) REFERENCES inventory_items (clinic_id, id)
);
"""

NEW_TABLES = {
    "attachments": "UPDATE (archived_at, archived_by, archive_reason)",
    "branch_prices": "", "waitlist": "UPDATE (status)", "suppliers": "UPDATE",
    "purchase_orders": "UPDATE (status, received_at)", "purchase_order_items": "",
}


def upgrade() -> None:
    op.execute(SCHEMA)
    current = "NULLIF(current_setting('app.clinic_id', true), '')::uuid"
    for table, extra in NEW_TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} TO medflow_app "
                   f"USING (clinic_id = {current}) WITH CHECK (clinic_id = {current})")
        op.execute(f"GRANT SELECT, INSERT{', ' + extra if extra else ''} ON {table} TO medflow_app")
    op.execute("GRANT UPDATE (difference_reason) ON cash_shifts TO medflow_app")
    op.execute("GRANT UPDATE (due_date, outcome, done_at, done_by) ON tasks TO medflow_app")


def downgrade() -> None:
    for table in reversed(list(NEW_TABLES)):
        op.execute(f"DROP TABLE {table}")
    for table, columns in [("treatment_items", ["surfaces", "doctor_id", "duration_min"]),
                           ("tooth_records", ["appointment_id"]),
                           ("cash_shifts", ["difference_reason"]),
                           ("appointments", ["series_id"]),
                           ("doctors", ["salary", "per_procedure"]),
                           ("tasks", ["category", "outcome"]),
                           ("users", ["totp_secret", "totp_enabled", "recovery_hashes"])]:
        op.execute(f"ALTER TABLE {table} " + ", ".join(f"DROP COLUMN {c}" for c in columns))
