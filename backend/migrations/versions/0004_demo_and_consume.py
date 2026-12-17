"""Demo tenants are marked explicitly; material consumption gets its own permission."""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE clinics ADD COLUMN is_demo boolean NOT NULL DEFAULT false")
    # The demo clinic is the one owning the login without "@" (the API cannot create those).
    op.execute("UPDATE clinics SET is_demo = true WHERE id IN "
               "(SELECT clinic_id FROM users WHERE email = 'egasi')")
    op.execute("INSERT INTO permissions (code) VALUES ('inventory.consume')")
    op.execute("INSERT INTO role_permissions (clinic_id, role_id, permission_code) "
               "SELECT clinic_id, id, 'inventory.consume' FROM roles WHERE code IN "
               "('owner', 'admin', 'dentist', 'assistant', 'inventory_manager')")


def downgrade() -> None:
    op.execute("DELETE FROM role_permissions WHERE permission_code = 'inventory.consume'")
    op.execute("DELETE FROM permissions WHERE code = 'inventory.consume'")
    op.execute("ALTER TABLE clinics DROP COLUMN is_demo")
