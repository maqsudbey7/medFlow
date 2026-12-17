"""Operator commands.

    python manage.py create-clinic   # interactive; you type the owner's password
    python manage.py seed-dev        # development only: demo clinic, random password in a file
"""
import getpass
import secrets
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from config import ROOT, get_settings
from services.demo import ensure_demo
from services.provisioning import create_clinic


def _owner_session() -> Session:
    url = get_settings().owner_database_url
    if not url:
        sys.exit("MEDFLOW_OWNER_DATABASE_URL is required")
    return Session(create_engine(url))


def cmd_create_clinic() -> None:
    values = {
        "clinic_name": input("Klinika nomi: ").strip(),
        "branch_name": input("Filial nomi: ").strip(),
        "owner_name": input("Egasining F.I.Sh.: ").strip(),
        "owner_email": input("Egasining emaili: ").strip(),
    }
    password = getpass.getpass("Parol (kamida 10 belgi): ")
    if not all(values.values()) or len(password) < 10 or password != getpass.getpass("Takrorlang: "):
        sys.exit("Empty field, short password or passwords do not match")
    with _owner_session() as db:
        create_clinic(db, owner_password=password, **values)
        db.commit()
    print("Klinika yaratildi")


def cmd_seed_demo() -> None:
    if get_settings().environment != "development":
        sys.exit("seed-demo is only allowed when MEDFLOW_ENVIRONMENT=development")
    with _owner_session() as db:
        ensure_demo(db)
        db.commit()
    print("Demo accounts are ready (password = login)")


def cmd_seed_dev() -> None:
    if get_settings().environment != "development":
        sys.exit("seed-dev is only allowed when MEDFLOW_ENVIRONMENT=development")
    email, password = "owner@demo.example.com", secrets.token_urlsafe(12)
    with _owner_session() as db:
        if db.execute(text("SELECT 1 FROM users WHERE email = :e"), {"e": email}).first():
            sys.exit("Demo clinic already exists (see dev-credentials.txt)")
        create_clinic(db, clinic_name="Demo Stomatologiya", branch_name="Markaziy filial",
                      owner_email=email, owner_name="Demo Egasi", owner_password=password,
                      must_change_password=False)
        db.commit()
    (ROOT / "dev-credentials.txt").write_text(f"email: {email}\npassword: {password}\n")
    print("Demo clinic created. Credentials written to dev-credentials.txt")


if __name__ == "__main__":
    commands = {"create-clinic": cmd_create_clinic, "seed-dev": cmd_seed_dev,
                "seed-demo": cmd_seed_demo}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
