import time
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from conftest import PASSWORD, Api, patient_data, staff
from main import app
from services import extras
from utils import totp

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
MONDAY = date.today() + timedelta(days=14 - date.today().weekday())


def setup(a):
    owner = Api(a["email"])
    patient = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    return owner, patient


def upload(api, patient, data, name="x.png"):
    return api.client.post(f"/api/v1/patients/{patient}/files", params={"name": name, "category": "xray"},
                           content=data, headers=api.headers)


def test_files_are_checked_by_content_and_private(a, b):
    owner, patient = setup(a)
    assert upload(owner, patient, b"<html><script>", "x.png").status_code == 415
    assert upload(owner, patient, PNG + b"0" * extras.MAX_FILE).status_code == 413
    fid = upload(owner, patient, PNG, "../../e\"vil.png").json()["id"]
    got = owner.get(f"/files/{fid}")
    assert got.content == PNG and got.headers["content-type"] == "image/png"
    assert "sandbox" in got.headers["content-security-policy"]
    name = owner.get(f"/patients/{patient}/files").json()[0]["file_name"]
    assert "/" not in name and '"' not in name
    assert TestClient(app).get(f"/api/v1/files/{fid}").status_code == 401
    assert Api(b["email"]).get(f"/files/{fid}").status_code == 404
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert reception.get(f"/files/{fid}").status_code == 403
    assert owner.post(f"/files/{fid}/archive", {"reason": "xato fayl"}).status_code == 204
    assert owner.get(f"/files/{fid}").status_code == 404


def test_branch_price_applies_from_its_date(a):
    owner, patient = setup(a)
    service = owner.post("/services", {"name": "S", "price": "1000"}).json()["id"]
    for price, day in [("1500", date.today() - timedelta(days=5)), ("9999", date.today() + timedelta(days=5))]:
        assert owner.post("/branch-prices", {"service_id": service, "branch_id": a["branch"],
                                             "price": price, "valid_from": day.isoformat()}).status_code == 201
    invoice = owner.post("/invoices", {"patient_id": patient, "branch_id": a["branch"],
                                       "lines": [{"service_id": service}]}).json()
    assert float(invoice["total"]) == 1500


def test_recurring_visits_are_all_or_nothing(a):
    owner, patient = setup(a)
    doctor = owner.post("/doctors", {"user_id": owner.me["user"]["id"]}).json()["id"]
    owner.put(f"/doctors/{doctor}/schedule", {"branch_id": a["branch"], "intervals": [
        {"weekday": 0, "start_time": "09:00", "end_time": "18:00"}]})
    body = {"branch_id": a["branch"], "patient_id": patient, "doctor_id": doctor,
            "starts_at": f"{MONDAY}T10:00", "duration_min": 30}
    blocker = {**body, "starts_at": f"{MONDAY + timedelta(weeks=2)}T10:00"}
    assert owner.post("/appointments", blocker).status_code == 201
    refused = owner.post("/appointments/series", {**body, "count": 4})
    assert refused.status_code == 409
    assert refused.json()["error"]["details"]["date"] == (MONDAY + timedelta(weeks=2)).isoformat()
    listed = owner.get("/appointments", params={"patient_id": patient}).json()
    assert len(listed) == 1  # nothing from the failed series
    assert len(owner.post("/appointments/series", {**body, "starts_at": f"{MONDAY}T12:00",
                                                  "count": 3}).json()) == 3


def test_waitlist_purchasing_and_follow_up(a):
    owner, patient = setup(a)
    entry = owner.post("/waitlist", {"branch_id": a["branch"], "patient_id": patient,
                                     "from_date": date.today().isoformat()}).json()["id"]
    assert len(owner.get("/waitlist").json()) == 1
    assert owner.post(f"/waitlist/{entry}/status", {"status": "booked"}).status_code == 204
    assert owner.get("/waitlist").json() == []

    item = owner.post("/inventory-items", {"name": "x", "unit": "dona"}).json()["id"]
    supplier = owner.post("/suppliers", {"name": "Med Savdo"}).json()["id"]
    order = owner.post("/purchase-orders", {"branch_id": a["branch"], "supplier_id": supplier,
                                            "items": [{"item_id": item, "quantity": "10", "unit_cost": "500"}]}).json()["id"]
    url = f"/purchase-orders/{order}/status"
    soon = (date.today() + timedelta(days=30)).isoformat()
    assert owner.post(url, {"status": "received", "batch": "B1", "expires_on": soon}).status_code == 204
    assert owner.post(url, {"status": "received"}).status_code == 409
    assert float(owner.get(f"/stock?branch_id={a['branch']}").json()[0]["quantity"]) == 10
    assert owner.get(f"/expiring?branch_id={a['branch']}").json()[0]["batch"] == "B1"

    task = owner.post("/tasks", {"patient_id": patient, "title": "t", "category": "missed",
                                 "due_date": date.today().isoformat()}).json()["id"]
    later = (date.today() + timedelta(days=3)).isoformat()
    assert owner.post(f"/tasks/{task}/follow-up", {"outcome": "ko'tarmadi", "next_date": later}).status_code == 204
    assert owner.get("/reminders").json()["tasks"][0]["outcome"] == "ko'tarmadi"
    assert owner.post(f"/tasks/{task}/follow-up", {"outcome": "gaplashildi"}).status_code == 204
    assert owner.get("/reminders").json()["tasks"] == []


def test_two_factor_sign_in_and_recovery(a):
    owner, _ = setup(a)
    secret = owner.post("/auth/mfa/setup").json()["secret"]
    assert owner.post("/auth/mfa/enable", {"code": "000000"}).status_code in (400, 200)
    codes = owner.post("/auth/mfa/enable", {"code": totp.code_at(secret, time.time())}).json()["recovery_codes"]
    login = lambda code=None: TestClient(app).post("/api/v1/auth/login", json={
        "email": a["email"], "password": PASSWORD, "code": code})
    assert login().json()["error"]["code"] == "mfa_required"
    assert login("123").json()["error"]["code"] == "wrong_code"
    assert login(totp.code_at(secret, time.time())).status_code == 204
    assert login(codes[0]).status_code == 204
    assert login(codes[0]).status_code == 401  # single use
    for _ in range(10):
        login("999999x")
    assert login(totp.code_at(secret, time.time())).status_code == 429


def test_totp_matches_the_rfc_example():
    assert totp.code_at("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59) == "287082"


def test_cash_difference_needs_a_reason_and_plan_reports_progress(a):
    owner, patient = setup(a)
    shift = owner.post("/cash-shifts", {"branch_id": a["branch"], "opening_amount": "0"}).json()["id"]
    refused = owner.post(f"/cash-shifts/{shift}/close", {"counted_amount": "5"})
    assert refused.json()["error"]["code"] == "difference_reason_required"
    service = owner.post("/services", {"name": "S", "price": "1000"}).json()["id"]
    plan = owner.post(f"/patients/{patient}/plans", {"title": "P", "items": [
        {"service_id": service, "tooth": 16, "surfaces": "MO", "duration_min": 40},
        {"service_id": service, "tooth": 17}]}).json()["id"]
    owner.post(f"/plans/{plan}/decision", {"status": "approved", "note": "yozma"})
    first = owner.get(f"/patients/{patient}/plans").json()[0]
    assert first["items"][0]["surfaces"] == "MO" and first["progress"] == "approved"
    owner.post(f"/treatment-items/{first['items'][0]['id']}/status", {"status": "completed"})
    assert owner.get(f"/patients/{patient}/plans").json()[0]["progress"] == "partial"
