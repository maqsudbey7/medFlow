"""Regression tests for the P0 audit findings (docs/REMEDIATION_PLAN.md)."""
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from config import get_settings
from conftest import PASSWORD, Api, owner_engine, patient_data, staff
from main import app
from services.demo import disable_demo, ensure_demo

LOGIN = "/api/v1/auth/login"


def fail(client, email, ip):
    return client.post(LOGIN, json={"email": email, "password": "wrong"},
                       headers={"X-Forwarded-For": ip}).status_code


def test_spoofed_forwarded_header_does_not_evade_the_limit(a):
    client = TestClient(app)
    codes = [fail(client, f"u{i}@x.example.com", f"10.0.{i}.1") for i in range(35)]
    assert 429 in codes


def test_only_the_configured_proxy_entry_is_believed(a, monkeypatch):
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", 1)
    client = TestClient(app)
    codes = [fail(client, f"u{i}@x.example.com", f"10.0.{i}.1, 203.0.113.7") for i in range(35)]
    assert 429 in codes  # the forged left part is ignored
    assert fail(client, "other@x.example.com", "203.0.113.8") == 401


def test_a_stranger_cannot_lock_someone_out(a, monkeypatch):
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", 1)
    client = TestClient(app)
    for i in range(60):
        fail(client, a["email"], f"198.51.100.{i}")
    ok = client.post(LOGIN, json={"email": a["email"], "password": PASSWORD},
                     headers={"X-Forwarded-For": "203.0.113.9"})
    assert ok.status_code == 204


def test_weak_passwords_are_rejected(a):
    response = Api(a["email"]).post("/auth/change-password",
                                    {"current_password": PASSWORD, "new_password": "1234567890"})
    assert response.status_code == 422


def _seed(fn):
    with Session(owner_engine) as db:
        fn(db)
        db.commit()


def test_demo_cannot_be_used_once_switched_off_or_in_production(a, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "demo", True)
    _seed(ensure_demo)
    visitor = Api("admin", "admin")
    for attribute, value in [("demo", False), ("environment", "production")]:
        with monkeypatch.context() as m:
            m.setattr(settings, attribute, value)
            assert visitor.get("/patients").status_code == 401, attribute
            assert TestClient(app).post(LOGIN, json={"email": "admin", "password": "admin"}
                                        ).status_code == 401
    monkeypatch.setattr(settings, "demo", False)
    _seed(disable_demo)
    monkeypatch.setattr(settings, "demo", True)
    assert visitor.get("/patients").status_code == 401  # session revoked, clinic closed
    assert Api(a["email"]).get("/patients").status_code == 200  # real clinics unaffected


def test_demo_structure_is_read_only_but_daily_work_is_not(a, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo", True)
    _seed(ensure_demo)
    owner = Api("egasi", "egasi")
    branch = owner.get("/branches").json()[0]
    for response in [
        owner.put(f"/branches/{branch['id']}", {"name": "X", "is_active": False}),
        owner.post("/branches", {"name": "New"}),
        owner.post("/users", {"email": "v@x.example.com", "full_name": "v", "password": PASSWORD,
                              "assignments": [{"role_id": str(uuid.uuid4())}]}),
        owner.post("/services", {"name": "x", "price": "1"}),
    ]:
        assert response.status_code == 403 and response.json()["error"]["code"] == "demo_read_only"
    assert owner.get("/users").status_code == 200
    assert owner.post("/patients", patient_data(branch["id"])).status_code == 201
    assert Api(a["email"]).post("/branches", {"name": "Second"}).status_code == 201


def _two_branches(a):
    owner = Api(a["email"])
    second = owner.post("/branches", {"name": "Second"}).json()["id"]
    patient = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    service = owner.post("/services", {"name": "S", "price": "1000"}).json()["id"]
    invoice = owner.post("/invoices", {"patient_id": patient, "branch_id": a["branch"],
                                       "lines": [{"service_id": service}]}).json()["id"]
    return owner, second, patient, invoice


def test_cashier_cannot_touch_another_branchs_invoice(a):
    owner, second, patient, invoice = _two_branches(a)
    cashier = staff(owner, "cashier", "k@a.example.com", branch_id=second)
    owner.put(f"/patients/{patient}", {**patient_data(second), "version": 1})
    body = {"patient_id": patient, "branch_id": second, "amount": "500", "method": "card",
            "idempotency_key": str(uuid.uuid4())}
    refused = cashier.post("/payments", {**body, "invoice_id": invoice})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "invoice_other_branch"
    advance = cashier.post("/payments", body).json()["id"]
    url = f"/payments/{advance}/allocate"
    assert cashier.post(url, {"invoice_id": invoice}).status_code == 403
    assert owner.post(url, {"invoice_id": invoice}).status_code == 204  # covers both branches
    assert owner.post("/payments", {**body, "branch_id": a["branch"], "invoice_id": invoice,
                                    "idempotency_key": str(uuid.uuid4())}).status_code == 201


def test_role_change_does_not_silently_drop_assignments(a):
    owner, second, _, _ = _two_branches(a)
    user = staff(owner, "dentist", "d@a.example.com", branch_id=a["branch"])
    uid = user.me["user"]["id"]
    roles = {r["code"]: r["id"] for r in owner.get("/roles").json()}
    seen = [{"role_id": roles["dentist"], "branch_id": a["branch"]}]
    both = [*seen, {"role_id": roles["cashier"], "branch_id": second}]
    assert owner.put(f"/users/{uid}/roles", {"expected": seen, "assignments": both}).status_code == 200
    stale = owner.put(f"/users/{uid}/roles", {"expected": seen, "assignments": seen})
    assert stale.status_code == 409
    saved = next(u for u in owner.get("/users").json() if u["id"] == uid)
    assert len(saved["assignments"]) == 2


def test_lab_employee_orders_without_patient_record_access(a):
    owner, second, patient, _ = _two_branches(a)
    lab = staff(owner, "lab_employee", "l@a.example.com", branch_id=a["branch"])
    found = lab.get("/lab-orders/patients", params={"q": "Karim"}).json()
    assert [x["id"] for x in found] == [patient] and "phone" not in found[0]
    order = {"patient_id": patient, "branch_id": a["branch"], "partner": "p", "description": "d",
             "due_date": date.today().isoformat()}
    assert lab.post("/lab-orders", order).status_code == 201
    assert lab.get("/patients").status_code == 403
    assert lab.post("/lab-orders", {**order, "branch_id": second}).status_code == 403
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert reception.get("/lab-orders/patients", params={"q": "Karim"}).status_code == 403


@pytest.mark.parametrize("role", ["dentist", "assistant"])
def test_clinicians_record_consumption_only(a, role):
    owner = Api(a["email"])
    item = owner.post("/inventory-items", {"name": "x", "unit": "dona"}).json()["id"]
    base = {"branch_id": a["branch"], "item_id": item}
    owner.post("/stock-movements", {**base, "kind": "purchase", "quantity": "5"})
    user = staff(owner, role, f"{role}@a.example.com")
    assert user.post("/stock-movements", {**base, "kind": "consume", "quantity": "2"}).status_code == 201
    assert user.post("/stock-movements", {**base, "kind": "consume", "quantity": "9"}).status_code == 409
    for kind in ["purchase", "return", "adjust", "writeoff"]:
        body = {**base, "kind": kind, "quantity": "1", "reason": "test"}
        assert user.post("/stock-movements", body).status_code == 403, kind
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert reception.post("/stock-movements", {**base, "kind": "consume", "quantity": "1"}
                          ).status_code == 403
