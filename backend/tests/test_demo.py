import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from config import get_settings
from conftest import Api, owner_engine
from main import app
from services.demo import ACCOUNTS, ensure_demo


@pytest.fixture(autouse=True)
def demo_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "demo", True)


def seed():
    with Session(owner_engine) as db:
        ensure_demo(db)
        db.commit()


def test_every_role_signs_in_with_password_equal_to_login_and_seeding_repeats():
    seed()
    seed()
    for login, _, _ in ACCOUNTS:
        assert Api(login, login).me["user"]["must_change_password"] is False, login
    admin = Api("admin", "admin")
    assert admin.get("/patients").json()["total"] == 5
    assert len(admin.get("/users").json()) == len(ACCOUNTS)
    assert Api("stomatolog", "stomatolog").get("/doctors").json()[0]["full_name"].startswith("Dr.")


def test_demo_accounts_cannot_be_taken_over_and_see_no_other_clinic(a):
    seed()
    admin, owner = Api("admin", "admin"), Api("egasi", "egasi")
    change = {"current_password": "admin", "new_password": "a-new-long-password"}
    assert admin.post("/auth/change-password", change).status_code == 403
    uid = Api("kassir", "kassir").me["user"]["id"]
    assert owner.put(f"/users/{uid}/status", {"is_active": False}).status_code == 403
    assert owner.post(f"/users/{uid}/password",
                      {"password": "another-long-one"}).status_code == 403
    assert all("@" not in u["email"] for u in admin.get("/users").json())


def test_accounts_are_listed_only_when_the_demo_is_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "demo", False)
    assert TestClient(app).get("/api/v1/auth/demo").json() == {"accounts": []}
