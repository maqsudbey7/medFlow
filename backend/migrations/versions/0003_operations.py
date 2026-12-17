"""Services, dental chart, treatment plans, finance, inventory, laboratory and follow-up tasks.

Money and stock are ledgers: the application role can insert but never rewrite them.
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

NEW_PERMISSIONS = {
    "services.view": ["owner", "admin", "receptionist", "dentist", "assistant", "cashier",
                      "accountant"],
    "services.manage": ["owner", "admin"],
    "finance.view": ["owner", "admin", "receptionist", "cashier", "accountant"],
    "finance.collect": ["owner", "admin", "receptionist", "cashier", "accountant"],
    "finance.approve": ["owner", "admin", "accountant"],
    "inventory.view": ["owner", "admin", "dentist", "assistant", "inventory_manager"],
    "inventory.manage": ["owner", "admin", "inventory_manager"],
    "lab.view": ["owner", "admin", "dentist", "assistant", "lab_employee"],
    "lab.manage": ["owner", "admin", "dentist", "lab_employee"],
    "reports.view": ["owner", "admin", "accountant"],
}

CONDITIONS = [("Karies", "#dc2626"), ("Plomba", "#2563eb"), ("Koronka", "#ca8a04"),
              ("Kanal davolangan", "#7c3aed"), ("Implant", "#0d9488"),
              ("Olib tashlangan", "#475569")]

SCHEMA = """
ALTER TABLE clinics ADD COLUMN next_invoice_number integer NOT NULL DEFAULT 1;
ALTER TABLE doctors ADD COLUMN commission_percent numeric(5,2) NOT NULL DEFAULT 0
  CHECK (commission_percent BETWEEN 0 AND 100);

CREATE TABLE services (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL REFERENCES clinics(id),
  name varchar(200) NOT NULL, category varchar(100),
  price numeric(14,2) NOT NULL CHECK (price >= 0),
  is_active boolean NOT NULL DEFAULT true,
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, name)
);
CREATE TABLE service_prices (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, service_id uuid NOT NULL,
  price numeric(14,2) NOT NULL, user_id uuid, created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (clinic_id, service_id) REFERENCES services (clinic_id, id)
);

CREATE TABLE dental_conditions (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL REFERENCES clinics(id),
  name varchar(100) NOT NULL, color char(7) NOT NULL CHECK (color ~ '^#[0-9a-f]{6}$'),
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, name)
);
CREATE TABLE tooth_records (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  tooth integer NOT NULL CHECK (
    (tooth / 10 BETWEEN 1 AND 4 AND tooth % 10 BETWEEN 1 AND 8) OR
    (tooth / 10 BETWEEN 5 AND 8 AND tooth % 10 BETWEEN 1 AND 5)),
  surfaces varchar(5) NOT NULL DEFAULT '', condition_id uuid NOT NULL, note varchar(500),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  retracted_at timestamptz, retracted_by uuid, retraction_reason varchar(500),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, condition_id) REFERENCES dental_conditions (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX tooth_records_patient ON tooth_records (patient_id, created_at);

CREATE TABLE treatment_plans (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  title varchar(200) NOT NULL,
  status varchar(12) NOT NULL DEFAULT 'proposed'
    CHECK (status IN ('proposed','approved','cancelled')),
  approval_note varchar(500), approved_at timestamptz, approved_by uuid,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  UNIQUE (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE TABLE treatment_items (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, plan_id uuid NOT NULL, service_id uuid NOT NULL,
  name varchar(200) NOT NULL, tooth integer,
  quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 100),
  unit_price numeric(14,2) NOT NULL, discount numeric(14,2) NOT NULL DEFAULT 0,
  status varchar(12) NOT NULL DEFAULT 'planned'
    CHECK (status IN ('planned','in_progress','completed','cancelled')),
  completed_at timestamptz, completed_by uuid,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  CHECK (discount >= 0 AND discount <= unit_price * quantity),
  UNIQUE (clinic_id, id),
  FOREIGN KEY (clinic_id, plan_id) REFERENCES treatment_plans (clinic_id, id),
  FOREIGN KEY (clinic_id, service_id) REFERENCES services (clinic_id, id),
  FOREIGN KEY (clinic_id, completed_by) REFERENCES users (clinic_id, id)
);

CREATE TABLE cash_shifts (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  opening_amount numeric(14,2) NOT NULL CHECK (opening_amount >= 0),
  opened_by uuid NOT NULL, opened_at timestamptz NOT NULL DEFAULT now(),
  closed_by uuid, closed_at timestamptz, counted_amount numeric(14,2),
  expected_amount numeric(14,2),
  UNIQUE (clinic_id, id),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, opened_by) REFERENCES users (clinic_id, id)
);
CREATE UNIQUE INDEX cash_shifts_one_open ON cash_shifts (branch_id) WHERE closed_at IS NULL;

CREATE TABLE invoices (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  patient_id uuid NOT NULL, number integer NOT NULL,
  total numeric(14,2) NOT NULL CHECK (total >= 0),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  voided_at timestamptz, voided_by uuid, void_reason varchar(500),
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, number),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE TABLE invoice_items (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, invoice_id uuid NOT NULL,
  service_id uuid NOT NULL, treatment_item_id uuid, name varchar(200) NOT NULL,
  quantity integer NOT NULL CHECK (quantity > 0), unit_price numeric(14,2) NOT NULL,
  discount numeric(14,2) NOT NULL DEFAULT 0, amount numeric(14,2) NOT NULL CHECK (amount >= 0),
  FOREIGN KEY (clinic_id, invoice_id) REFERENCES invoices (clinic_id, id),
  FOREIGN KEY (clinic_id, service_id) REFERENCES services (clinic_id, id),
  FOREIGN KEY (clinic_id, treatment_item_id) REFERENCES treatment_items (clinic_id, id)
);
CREATE TABLE payments (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  patient_id uuid NOT NULL, amount numeric(14,2) NOT NULL CHECK (amount > 0),
  method varchar(10) NOT NULL CHECK (method IN ('cash','card','transfer')),
  shift_id uuid, idempotency_key uuid NOT NULL,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  CHECK (method <> 'cash' OR shift_id IS NOT NULL),
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, idempotency_key),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, shift_id) REFERENCES cash_shifts (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE TABLE payment_allocations (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, payment_id uuid NOT NULL,
  invoice_id uuid NOT NULL, amount numeric(14,2) NOT NULL CHECK (amount > 0),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, payment_id) REFERENCES payments (clinic_id, id),
  FOREIGN KEY (clinic_id, invoice_id) REFERENCES invoices (clinic_id, id)
);
CREATE TABLE refunds (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  payment_id uuid NOT NULL, invoice_id uuid,
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  method varchar(10) NOT NULL, shift_id uuid, reason varchar(500) NOT NULL,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, payment_id) REFERENCES payments (clinic_id, id),
  FOREIGN KEY (clinic_id, invoice_id) REFERENCES invoices (clinic_id, id),
  FOREIGN KEY (clinic_id, shift_id) REFERENCES cash_shifts (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE TABLE expenses (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  category varchar(100) NOT NULL, description varchar(500),
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  method varchar(10) NOT NULL CHECK (method IN ('cash','card','transfer')),
  shift_id uuid, created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  reversed_at timestamptz, reversed_by uuid, reversal_reason varchar(500),
  CHECK (method <> 'cash' OR shift_id IS NOT NULL),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, shift_id) REFERENCES cash_shifts (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);

CREATE TABLE inventory_items (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL REFERENCES clinics(id),
  name varchar(200) NOT NULL, unit varchar(20) NOT NULL,
  min_quantity numeric(12,3) NOT NULL DEFAULT 0 CHECK (min_quantity >= 0),
  is_active boolean NOT NULL DEFAULT true,
  UNIQUE (clinic_id, id), UNIQUE (clinic_id, name)
);
CREATE TABLE stock_movements (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL, item_id uuid NOT NULL,
  kind varchar(10) NOT NULL CHECK (kind IN ('purchase','consume','return','writeoff','adjust')),
  quantity numeric(12,3) NOT NULL CHECK (quantity <> 0),
  unit_cost numeric(14,2), supplier varchar(200), batch varchar(100), expires_on date,
  reason varchar(500), created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, item_id) REFERENCES inventory_items (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX stock_movements_item ON stock_movements (item_id, branch_id);

CREATE TABLE lab_orders (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, branch_id uuid NOT NULL,
  patient_id uuid NOT NULL, partner varchar(200) NOT NULL, description varchar(1000) NOT NULL,
  tooth integer, cost numeric(14,2) NOT NULL DEFAULT 0 CHECK (cost >= 0), due_date date NOT NULL,
  status varchar(12) NOT NULL DEFAULT 'ordered'
    CHECK (status IN ('ordered','in_progress','received','delivered','cancelled')),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, branch_id) REFERENCES branches (clinic_id, id),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);

CREATE TABLE tasks (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  title varchar(300) NOT NULL, due_date date NOT NULL,
  done_at timestamptz, done_by uuid,
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
"""

# table -> extra privileges beyond SELECT, INSERT
TABLES = {
    "services": "UPDATE", "service_prices": "", "dental_conditions": "",
    "tooth_records": "UPDATE (retracted_at, retracted_by, retraction_reason)",
    "treatment_plans": "UPDATE", "treatment_items": "UPDATE (status, completed_at, completed_by)",
    "cash_shifts": "UPDATE (closed_by, closed_at, counted_amount, expected_amount)",
    "invoices": "UPDATE (voided_at, voided_by, void_reason)", "invoice_items": "",
    "payments": "", "payment_allocations": "", "refunds": "",
    "expenses": "UPDATE (reversed_at, reversed_by, reversal_reason)",
    "inventory_items": "UPDATE", "stock_movements": "",
    "lab_orders": "UPDATE (status)", "tasks": "UPDATE (done_at, done_by)",
}


def upgrade() -> None:
    op.execute(SCHEMA)
    current = "NULLIF(current_setting('app.clinic_id', true), '')::uuid"
    for table, extra in TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} TO medflow_app "
                   f"USING (clinic_id = {current}) WITH CHECK (clinic_id = {current})")
        op.execute(f"GRANT SELECT, INSERT{', ' + extra if extra else ''} ON {table} TO medflow_app")
    for code, roles in NEW_PERMISSIONS.items():
        op.execute(f"INSERT INTO permissions (code) VALUES ('{code}')")
        names = ", ".join(f"'{r}'" for r in roles)
        op.execute("INSERT INTO role_permissions (clinic_id, role_id, permission_code) "
                   f"SELECT clinic_id, id, '{code}' FROM roles WHERE code IN ({names})")
    # Starter dental labels for existing and future clinics. A dentist must review them.
    values = ", ".join(f"('{n}', '{c}')" for n, c in CONDITIONS)
    op.execute(f"""
        CREATE FUNCTION seed_dental_conditions() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          INSERT INTO dental_conditions (id, clinic_id, name, color)
          SELECT gen_random_uuid(), NEW.id, v.name, v.color
          FROM (VALUES {values}) AS v(name, color);
          RETURN NEW;
        END $$""")
    op.execute("CREATE TRIGGER clinic_dental_conditions AFTER INSERT ON clinics "
               "FOR EACH ROW EXECUTE FUNCTION seed_dental_conditions()")
    op.execute(f"INSERT INTO dental_conditions (id, clinic_id, name, color) "
               f"SELECT gen_random_uuid(), c.id, v.name, v.color FROM clinics c "
               f"CROSS JOIN (VALUES {values}) AS v(name, color)")
    # A forged X-Forwarded-For must not defeat the limit: also count by address alone.
    op.execute("CREATE INDEX login_attempts_by_email ON login_attempts (email, created_at)")


def downgrade() -> None:
    op.execute("DROP TRIGGER clinic_dental_conditions ON clinics")
    op.execute("DROP FUNCTION seed_dental_conditions()")
    op.execute("DROP INDEX login_attempts_by_email")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE {table}")
    op.execute("ALTER TABLE doctors DROP COLUMN commission_percent")
    op.execute("ALTER TABLE clinics DROP COLUMN next_invoice_number")
    codes = ", ".join(f"'{c}'" for c in NEW_PERMISSIONS)
    op.execute(f"DELETE FROM role_permissions WHERE permission_code IN ({codes})")
    op.execute(f"DELETE FROM permissions WHERE code IN ({codes})")
