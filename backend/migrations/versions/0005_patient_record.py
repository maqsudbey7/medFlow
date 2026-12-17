"""Extra patient fields, medical record entries, consents and a 'tooth is missing' marker."""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SCHEMA = """
ALTER TABLE patients ADD COLUMN phone2 varchar(16), ADD COLUMN email varchar(254),
  ADD COLUMN notes varchar(1000);

CREATE TABLE medical_entries (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  kind varchar(12) NOT NULL CHECK (kind IN ('condition','medication','history','note')),
  title varchar(200) NOT NULL, details varchar(2000),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  retracted_at timestamptz, retracted_by uuid, retraction_reason varchar(500),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX medical_entries_patient ON medical_entries (patient_id, created_at);

CREATE TABLE patient_consents (
  id uuid PRIMARY KEY, clinic_id uuid NOT NULL, patient_id uuid NOT NULL,
  kind varchar(12) NOT NULL CHECK (kind IN ('treatment','data','marketing')),
  method varchar(8) NOT NULL CHECK (method IN ('written','verbal')),
  note varchar(500),
  created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  revoked_at timestamptz, revoked_by uuid, revocation_reason varchar(500),
  FOREIGN KEY (clinic_id, patient_id) REFERENCES patients (clinic_id, id),
  FOREIGN KEY (clinic_id, created_by) REFERENCES users (clinic_id, id)
);
CREATE INDEX patient_consents_patient ON patient_consents (patient_id);

ALTER TABLE dental_conditions ADD COLUMN marks_missing boolean NOT NULL DEFAULT false;
UPDATE dental_conditions SET marks_missing = true WHERE name = 'Olib tashlangan';
CREATE OR REPLACE FUNCTION seed_dental_conditions() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO dental_conditions (id, clinic_id, name, color, marks_missing)
  SELECT gen_random_uuid(), NEW.id, v.name, v.color, v.missing
  FROM (VALUES ('Karies', '#dc2626', false), ('Plomba', '#2563eb', false),
               ('Koronka', '#ca8a04', false), ('Kanal davolangan', '#7c3aed', false),
               ('Implant', '#0d9488', false), ('Olib tashlangan', '#475569', true))
       AS v(name, color, missing);
  RETURN NEW;
END $$;
"""


def upgrade() -> None:
    op.execute(SCHEMA)
    current = "NULLIF(current_setting('app.clinic_id', true), '')::uuid"
    for table, columns in [("medical_entries", "retracted_at, retracted_by, retraction_reason"),
                           ("patient_consents", "revoked_at, revoked_by, revocation_reason")]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} TO medflow_app "
                   f"USING (clinic_id = {current}) WITH CHECK (clinic_id = {current})")
        op.execute(f"GRANT SELECT, INSERT, UPDATE ({columns}) ON {table} TO medflow_app")


def downgrade() -> None:
    op.execute("DROP TABLE medical_entries")
    op.execute("DROP TABLE patient_consents")
    op.execute("ALTER TABLE dental_conditions DROP COLUMN marks_missing")
    op.execute("ALTER TABLE patients DROP COLUMN phone2, DROP COLUMN email, DROP COLUMN notes")
