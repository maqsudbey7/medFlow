import os
from pathlib import Path

import pytest

# Point every setting at the dedicated test database before the app is imported.
_env_file = Path(__file__).resolve().parents[2] / ".env"
_env = dict(line.split("=", 1) for line in _env_file.read_text().splitlines()
            if "=" in line and not line.startswith("#")) if _env_file.exists() else {}


def _test_url(name: str) -> str:
    url = os.environ.get(name) or _env[name]
    return url.rsplit("/", 1)[0] + "/medflow_test"


os.environ["MEDFLOW_DATABASE_URL"] = _test_url("MEDFLOW_DATABASE_URL")
os.environ["MEDFLOW_OWNER_DATABASE_URL"] = _test_url("MEDFLOW_OWNER_DATABASE_URL")
os.environ["MEDFLOW_COOKIE_SECURE"] = "false"
os.environ["MEDFLOW_ENVIRONMENT"] = "test"
os.environ["MEDFLOW_DEMO"] = "false"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from main import app  # noqa: E402
from services.provisioning import create_clinic  # noqa: E402

PASSWORD = "Test-only-passw0rd"
owner_engine = create_engine(os.environ["MEDFLOW_OWNER_DATABASE_URL"])


@pytest.fixture(scope="session", autouse=True)
def schema():
    with owner_engine.begin() as connection:
        assert connection.execute(text("SELECT current_database()")).scalar() == "medflow_test"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    command.downgrade(config, "base")  # exercise the downgrade path too
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def clean(schema):
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE clinics, login_attempts CASCADE"))


class Api:
    """A logged-in browser: keeps cookies and sends the CSRF header."""

    def __init__(self, email: str, password: str = PASSWORD):
        self.client = TestClient(app)
        response = self.client.post("/api/v1/auth/login",
                                    json={"email": email, "password": password})
        assert response.status_code == 204, response.text
        self.me = self.client.get("/api/v1/auth/me").json()
        self.headers = {"X-CSRF-Token": self.me["csrf_token"]}

    def get(self, path, **kw):
        return self.client.get("/api/v1" + path, **kw)

    def post(self, path, json=None):
        return self.client.post("/api/v1" + path, json=json, headers=self.headers)

    def put(self, path, json=None):
        return self.client.put("/api/v1" + path, json=json, headers=self.headers)


def make_clinic(slug: str) -> dict:
    with Session(owner_engine) as db:
        clinic, branch, user = create_clinic(
            db, clinic_name=f"Clinic {slug}", branch_name="Main", owner_name="Owner",
            owner_email=f"owner@{slug}.example.com", owner_password=PASSWORD,
            must_change_password=False)
        ids = {"clinic": str(clinic.id), "branch": str(branch.id), "email": user.email}
        db.commit()
    return ids


def staff(owner: Api, role: str, email: str, branch_id: str | None = None) -> Api:
    """Create a user with one role, complete the forced password change, return their Api."""
    role_id = next(r["id"] for r in owner.get("/roles").json() if r["code"] == role)
    created = owner.post("/users", {"email": email, "full_name": role, "password": PASSWORD,
                                    "assignments": [{"role_id": role_id, "branch_id": branch_id}]})
    assert created.status_code == 201, created.text
    api = Api(email)
    assert api.post("/auth/change-password", {"current_password": PASSWORD,
                                              "new_password": PASSWORD + "-2"}).status_code == 204
    api.me = api.get("/auth/me").json()
    return api


def patient_data(branch_id: str, **extra) -> dict:
    return {"branch_id": branch_id, "last_name": "Karimov", "first_name": "Aziz",
            "phone": "+998 90 123-45-67", **extra}


@pytest.fixture
def a():
    return make_clinic("a")


@pytest.fixture
def b():
    return make_clinic("b")
