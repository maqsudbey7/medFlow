"""One-time local/server setup: least-privilege roles and databases. Safe to re-run."""
import os

import psycopg
from psycopg import sql

from config import ROOT


def env(name: str) -> str:
    if name not in os.environ:
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1]
    return os.environ[name]


def main() -> None:
    host, port = os.environ.get("PGHOST", "127.0.0.1"), os.environ.get("PGPORT", "54329")
    with psycopg.connect(host=host, port=port, user="postgres", dbname="postgres",
                         password=env("PGSUPERPASSWORD"), autocommit=True) as conn:
        for role, password in [("medflow_owner", env("MEDFLOW_OWNER_PASSWORD")),
                               ("medflow_app", env("MEDFLOW_APP_PASSWORD"))]:
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", [role]).fetchone():
                conn.execute(sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}"
                ).format(sql.Identifier(role), sql.Literal(password)))
        for database in ["medflow", "medflow_test"]:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", [database]).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER medflow_owner ENCODING 'UTF8'")
                             .format(sql.Identifier(database)))
    print("Roles and databases are ready")


if __name__ == "__main__":
    main()
