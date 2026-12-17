import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import PASSWORD, Api, patient_data, staff
from database import engine


def code(response) -> str:
    return response.json()["error"]["code"]


def ok(response, status=None):
    assert response.status_code == status if status else response.status_code < 300, response.text
    return response.json() if response.content else None


class Clinic:
    def __init__(self, data: dict):
        self.branch = data["branch"]
        self.email = data["email"]
        self.owner = Api(data["email"])
        self.patient = ok(self.owner.post("/patients", patient_data(self.branch)))["id"]
        self.service = ok(self.owner.post("/services",
                                          {"name": "Plomba", "price": "300000"}))["id"]

    def invoice(self, quantity=1, discount="0", api=None):
        return (api or self.owner).post("/invoices", {
            "patient_id": self.patient, "branch_id": self.branch,
            "lines": [{"service_id": self.service, "quantity": quantity, "discount": discount}]})

    def pay(self, amount, invoice=None, method="card", key=None, api=None):
        return (api or self.owner).post("/payments", {
            "patient_id": self.patient, "branch_id": self.branch, "amount": amount,
            "method": method, "invoice_id": invoice, "idempotency_key": key or str(uuid.uuid4())})

    def account(self):
        return ok(self.owner.get(f"/patients/{self.patient}/account"))


@pytest.fixture
def c(a):
    return Clinic(a)


def test_partial_payment_debt_and_overpayment(c):
    invoice = ok(c.invoice())["id"]
    ok(c.pay("100000", invoice))
    assert c.account()["debt"] == 200000
    assert code(c.pay("200001", invoice)) == "amount_exceeds_due"
    ok(c.pay("200000", invoice))
    assert c.account()["debt"] == 0


def test_prices_come_from_the_server_and_history_is_kept(c):
    first = ok(c.invoice())
    ok(c.owner.put(f"/services/{c.service}", {"name": "Plomba", "price": "400000"}))
    assert c.account()["invoices"][0]["total"] == 300000 and first["number"] == 1
    assert ok(c.invoice())["number"] == 2
    response = c.owner.post("/invoices", {"patient_id": c.patient, "branch_id": c.branch,
                                          "lines": [{"service_id": c.service, "unit_price": 1}]})
    assert response.status_code == 422


def test_retried_payment_is_taken_once_even_in_parallel(c, a):
    invoice = ok(c.invoice())["id"]
    key = str(uuid.uuid4())
    clients = [Api(a["email"]) for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda api: c.pay("50000", invoice, key=key, api=api), clients))
    assert len({ok(r)["id"] for r in results}) == 1
    assert c.account()["debt"] == 250000
    assert code(c.pay("60000", invoice, key=key)) == "idempotency_conflict"


def test_parallel_payments_cannot_overpay(c, a):
    invoice = ok(c.invoice())["id"]
    clients = [Api(a["email"]) for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda api: c.pay("300000", invoice, api=api).status_code, clients))
    assert codes == [201, 409, 409, 409]


def test_advance_refund_and_void(c):
    advance = ok(c.pay("500000"))["id"]
    invoice = ok(c.invoice())["id"]
    ok(c.owner.post(f"/payments/{advance}/allocate", {"invoice_id": invoice}))
    account = c.account()
    assert (account["debt"], account["advance"]) == (0, 200000)
    url = f"/invoices/{invoice}/void"
    assert code(c.owner.post(url, {"reason": "xato"})) == "invoice_has_payments"
    too_much = {"payment_id": advance, "invoice_id": invoice, "amount": "300001", "reason": "test"}
    assert code(c.owner.post("/refunds", too_much)) == "amount_exceeds_paid"
    ok(c.owner.post("/refunds", {**too_much, "amount": "300000"}))
    ok(c.owner.post("/refunds", {"payment_id": advance, "amount": "200000", "reason": "test"}))
    assert c.account()["advance"] == 0
    assert c.owner.post(url, {"reason": "xato"}).status_code == 204
    assert c.account()["debt"] == 0


def test_cash_needs_an_open_shift_and_is_reconciled(c):
    assert code(c.pay("1000", method="cash")) == "no_open_shift"
    shift = ok(c.owner.post("/cash-shifts",
                            {"branch_id": c.branch, "opening_amount": "100000"}))["id"]
    assert code(c.owner.post("/cash-shifts", {"branch_id": c.branch, "opening_amount": "0"})) \
        == "shift_already_open"
    ok(c.pay("50000", method="cash"))
    expense = ok(c.owner.post("/expenses", {"branch_id": c.branch, "category": "Ijara",
                                            "amount": "20000", "method": "cash"}))["id"]
    assert ok(c.owner.get(f"/cash-shifts?branch_id={c.branch}")) [0]["expected_amount"] == 130000
    assert c.owner.post(f"/cash-shifts/{shift}/close",
                        {"counted_amount": "129000", "difference_reason": "sinov"}).status_code == 204
    assert code(c.owner.post(f"/expenses/{expense}/reverse", {"reason": "xato"})) == "shift_closed"


def test_discount_refund_and_void_need_approval(c):
    reception = staff(c.owner, "receptionist", "r@a.example.com")
    assert code(c.invoice(discount="1000", api=reception)) == "discount_not_allowed"
    invoice = ok(c.invoice(api=reception))["id"]
    payment = ok(c.pay("1000", invoice, api=reception))["id"]
    body = {"payment_id": payment, "invoice_id": invoice, "amount": "1000", "reason": "test"}
    assert reception.post("/refunds", body).status_code == 403
    assert reception.post(f"/invoices/{invoice}/void", {"reason": "test"}).status_code == 403
    assert reception.get("/reports?date_from=2026-01-01&date_to=2026-01-02").status_code == 403


def test_plan_approval_progress_and_billing(c):
    plan = ok(c.owner.post(f"/patients/{c.patient}/plans", {
        "title": "Davolash", "items": [{"service_id": c.service, "tooth": 16}]}))
    item = ok(c.owner.get(f"/patients/{c.patient}/plans"))[0]["items"][0]["id"]
    step = f"/treatment-items/{item}/status"
    assert code(c.owner.post(step, {"status": "completed"})) == "plan_not_approved"
    assert ok(c.owner.get(f"/patients/{c.patient}/billable")) == []
    ok(c.owner.post(f"/plans/{plan['id']}/decision",
                    {"status": "approved", "note": "Og'zaki rozilik"}))
    ok(c.owner.post(step, {"status": "completed"}))
    assert code(c.owner.post(step, {"status": "cancelled"})) == "invalid_status_change"
    assert code(c.owner.post(f"/plans/{plan['id']}/decision",
                             {"status": "cancelled", "note": "xato"})) == "invalid_status_change"
    body = {"patient_id": c.patient, "branch_id": c.branch, "treatment_item_ids": [item]}
    ok(c.owner.post("/invoices", body))
    assert code(c.owner.post("/invoices", body)) == "not_billable"  # never billed twice


def test_dental_chart_keeps_history(c):
    condition = ok(c.owner.get("/dental-conditions"))[0]["id"]
    url = f"/patients/{c.patient}/teeth"
    record = ok(c.owner.post(url, {"tooth": 16, "surfaces": "MO", "condition_id": condition}))
    for bad in [{"tooth": 19}, {"tooth": 56}, {"tooth": 16, "surfaces": "OM"}]:
        assert c.owner.post(url, {"condition_id": condition, **bad}).status_code == 422, bad
    assert c.owner.post(f"/teeth/{record['id']}/retract", {"reason": "xato"}).status_code == 204
    history = ok(c.owner.get(url))
    assert len(history) == 1 and history[0]["retracted_at"]
    reception = staff(c.owner, "receptionist", "r@a.example.com")
    assert reception.get(url).status_code == 403


def test_stock_never_goes_negative(c, a):
    item = ok(c.owner.post("/inventory-items",
                           {"name": "Qo'lqop", "unit": "dona", "min_quantity": "5"}))["id"]
    base = {"branch_id": c.branch, "item_id": item}
    ok(c.owner.post("/stock-movements", {**base, "kind": "purchase", "quantity": "10"}))
    clients = [Api(a["email"]) for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda api: api.post(
            "/stock-movements", {**base, "kind": "consume", "quantity": "6"}).status_code, clients))
    assert codes == [201, 409, 409, 409]
    row = ok(c.owner.get(f"/stock?branch_id={c.branch}"))[0]
    assert (row["quantity"], row["low"]) == (4, True)
    assert c.owner.post("/stock-movements",
                        {**base, "kind": "writeoff", "quantity": "1"}).status_code == 422


def test_lab_tasks_reminders_and_report(c):
    order = ok(c.owner.post("/lab-orders", {
        "patient_id": c.patient, "branch_id": c.branch, "partner": "Lab", "description": "Koronka",
        "cost": "100000", "due_date": (date.today() - timedelta(days=1)).isoformat()}))["id"]
    assert ok(c.owner.get("/lab-orders"))[0]["late"]
    assert code(c.owner.post(f"/lab-orders/{order}/status", {"status": "delivered"})) \
        == "invalid_status_change"
    task = ok(c.owner.post("/tasks", {"patient_id": c.patient, "title": "Qo'ng'iroq",
                                      "due_date": date.today().isoformat()}))["id"]
    assert len(ok(c.owner.get("/reminders"))["tasks"]) == 1
    assert c.owner.post(f"/tasks/{task}/done").status_code == 204
    assert ok(c.owner.get("/reminders"))["tasks"] == []

    invoice = ok(c.invoice())["id"]
    ok(c.pay("100000", invoice))
    ok(c.owner.post("/expenses", {"branch_id": c.branch, "category": "x", "amount": "30000",
                                  "method": "transfer"}))
    start, end = date.today() - timedelta(days=1), date.today() + timedelta(days=1)
    report = ok(c.owner.get(f"/reports?date_from={start}&date_to={end}"))
    assert [report[k] for k in ("invoiced", "collected", "expenses", "cash_result",
                                "receivables", "lab_costs", "new_patients")] \
        == [300000, 100000, 30000, 70000, 200000, 100000, 1]


def test_other_clinic_sees_nothing_and_cannot_reference_anything(c, b):
    invoice = ok(c.invoice())["id"]
    payment = ok(c.pay("1000", invoice))["id"]
    other = Clinic(b)
    assert other.owner.get(f"/patients/{c.patient}/account").status_code == 404
    assert other.owner.get(f"/patients/{c.patient}/teeth").status_code == 404
    assert other.pay("1", invoice).status_code == 404
    assert other.owner.post("/refunds", {"payment_id": payment, "amount": "1",
                                         "reason": "test"}).status_code == 404
    assert code(other.owner.post("/invoices", {
        "patient_id": other.patient, "branch_id": other.branch,
        "lines": [{"service_id": c.service}]})) == "invalid_service"
    assert ok(other.owner.get("/services"))[0]["id"] == other.service


@pytest.mark.parametrize("statement", [
    "UPDATE payments SET amount = 1", "DELETE FROM payments", "UPDATE invoices SET total = 1",
    "UPDATE stock_movements SET quantity = 1", "DELETE FROM tooth_records",
    "UPDATE treatment_items SET unit_price = 0",
])
def test_ledgers_cannot_be_rewritten(a, statement):
    with pytest.raises(DBAPIError, match="permission denied|нет доступа"), engine.begin() as conn:
        conn.execute(text("SELECT set_config('app.clinic_id', :c, true)"), {"c": a["clinic"]})
        conn.execute(text(statement))


def test_change_roles_and_reset_password(c):
    user = staff(c.owner, "receptionist", "r@a.example.com")
    uid = user.me["user"]["id"]
    roles = {r["code"]: r["id"] for r in ok(c.owner.get("/roles"))}
    ok(c.owner.put(f"/users/{uid}/roles", {"assignments": [{"role_id": roles["assistant"]}]}))
    assert user.get("/patients").status_code == 200
    assert user.post("/patients", patient_data(c.branch)).status_code == 403
    assert c.owner.post(f"/users/{uid}/password", {"password": PASSWORD}).status_code == 204
    assert user.get("/patients").status_code == 401
    assert Api("r@a.example.com").me["user"]["must_change_password"]
    owner_id = c.owner.me["user"]["id"]
    admin = staff(c.owner, "admin", "adm@a.example.com")
    assert admin.post(f"/users/{owner_id}/password", {"password": PASSWORD}).status_code == 403
