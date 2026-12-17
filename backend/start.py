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
from psycopg import sql
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

APP_ROLE = "medflow_app"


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
    command.upgrade(Config(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "alembic.ini")), "head")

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

    if os.environ.get("MEDFLOW_DEMO", "").lower() == "true":
        from services.demo import ensure_demo
        engine = create_engine(owner)
        with Session(engine) as db:
            ensure_demo(db)
            db.commit()
        engine.dispose()
        print("Demo clinic is ready")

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
                          "--proxy-headers", "--forwarded-allow-ips", "*"])


if __name__ == "__main__":
    main()
