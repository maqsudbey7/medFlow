"""Production entry point for a managed PostgreSQL (no superuser): set up, then serve.

1. Creates the restricted role the API runs as (RLS applies to it).
2. Applies migrations with the database owner.
3. Creates the first clinic from MEDFLOW_FIRST_* variables, only if none exists.
4. Starts the API without the owner credentials in its environment.
"""
import os
import sys

import psycopg
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from psycopg import sql
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from config import get_settings

APP_ROLE = "medflow_app"


def migrate(owner) -> None:
    """Upgrade, unless the database is newer than this code (a rolled back release).
    Migrations only add things, so an older release can run on a newer schema."""
    here = os.path.dirname(os.path.abspath(__file__))
    config = Config(os.path.join(here, "alembic.ini"))
    engine = create_engine(owner)
    with engine.connect() as conn:
        has_table = conn.execute(text("SELECT to_regclass('alembic_version')")).scalar()
        current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar() \
            if has_table else None
    engine.dispose()
    known = {script.revision for script in ScriptDirectory.from_config(config).walk_revisions()}
    if current and current not in known:
        print(f"Database revision {current} is newer than this release: migrations skipped")
        return
    command.upgrade(config, "head")


def main() -> None:
    owner = make_url(os.environ["MEDFLOW_OWNER_DATABASE_URL"].replace(
        "postgres://", "postgresql://", 1)).set(drivername="postgresql+psycopg")
    password = os.environ["MEDFLOW_APP_PASSWORD"]
    plain = owner.set(drivername="postgresql").render_as_string(hide_password=False)

    with psycopg.connect(plain, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [APP_ROLE]).fetchone()
        statement = "ALTER ROLE {} PASSWORD {}" if exists else \
            "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}"
        try:
            conn.execute(sql.SQL(statement).format(sql.Identifier(APP_ROLE),
                                                   sql.Literal(password)))
        except psycopg.errors.InsufficientPrivilege:
            if not exists:  # never fall back to the owner: it would bypass tenant isolation
                sys.exit("The database user cannot create roles. Create 'medflow_app' manually.")

    os.environ["MEDFLOW_OWNER_DATABASE_URL"] = owner.render_as_string(hide_password=False)
    app_url = owner.set(username=APP_ROLE, password=password).render_as_string(hide_password=False)
    os.environ["MEDFLOW_DATABASE_URL"] = app_url
    migrate(owner)

    email = os.environ.get("MEDFLOW_FIRST_OWNER_EMAIL", "").strip()
    first_password = os.environ.get("MEDFLOW_FIRST_OWNER_PASSWORD", "")
    if email and first_password:
        from services.provisioning import create_clinic
        engine = create_engine(owner)
        with Session(engine) as db:
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext('medflow-first-clinic'))"))
            if not db.execute(text("SELECT 1 FROM clinics LIMIT 1")).first():
                if len(first_password) < 10:
                    sys.exit("MEDFLOW_FIRST_OWNER_PASSWORD must have at least 10 characters")
                create_clinic(db, clinic_name=os.environ.get("MEDFLOW_FIRST_CLINIC", "Klinika"),
                              branch_name="Markaziy filial", owner_email=email,
                              owner_name=os.environ.get("MEDFLOW_FIRST_OWNER_NAME", "Egasi"),
                              owner_password=first_password)  # must be changed at first login
                db.commit()
                print("First clinic created")
        engine.dispose()

    settings = get_settings()
    if settings.demo and not settings.demo_allowed:
        sys.exit("MEDFLOW_DEMO is not allowed in production. Set MEDFLOW_ENVIRONMENT=demo "
                 "for a test site, or remove MEDFLOW_DEMO.")
    engine = create_engine(owner)
    with Session(engine) as db:
        from services.demo import disable_demo, ensure_demo
        (ensure_demo if settings.demo_allowed else disable_demo)(db)
        db.commit()
    engine.dispose()

    if "--check" in sys.argv:
        with create_engine(app_url).connect() as conn:
            flags = conn.execute(text("SELECT current_user, rolsuper, rolbypassrls FROM pg_roles "
                                      "WHERE rolname = current_user")).one()
            print("API role:", tuple(flags))
        return

    for name in list(os.environ):
        if name.startswith(("MEDFLOW_OWNER_", "MEDFLOW_FIRST_", "MEDFLOW_APP_")):
            del os.environ[name]
    os.execvp("uvicorn", ["uvicorn", "main:app", "--host", "0.0.0.0",
                          "--port", os.environ.get("PORT", "8000"),
                          "--no-proxy-headers"])


if __name__ == "__main__":
    main()
