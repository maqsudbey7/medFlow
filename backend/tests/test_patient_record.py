from conftest import Api, patient_data, staff


def test_record_and_consent_are_appended_and_withdrawn_never_deleted(a):
    api = Api(a["email"])
    pid = api.post("/patients", patient_data(a["branch"], phone2="901112233",
                                             email="p@example.com", notes="eslatma")).json()["id"]
    entry = api.post(f"/patients/{pid}/record", {"kind": "condition", "title": "Diabet"}).json()
    consent = api.post(f"/patients/{pid}/consents",
                       {"kind": "treatment", "method": "written"}).json()
    assert api.post(f"/patients/record/{entry['id']}/retract", {"reason": "xato"}).status_code == 204
    assert api.post(f"/patients/record/{entry['id']}/retract", {"reason": "xato"}).status_code == 404
    assert api.post(f"/patients/consents/{consent['id']}/revoke",
                    {"reason": "bemor so'radi"}).status_code == 204
    assert api.get(f"/patients/{pid}/record").json()[0]["retracted_at"]
    assert api.get(f"/patients/{pid}/consents").json()[0]["revoked_at"]
    actions = {x["action"] for x in api.get(f"/patients/{pid}/activity").json()}
    assert {"patient.created", "consent.revoked", "medical.entry_retracted"} <= actions


def test_record_permissions_and_isolation(a, b):
    owner = Api(a["email"])
    pid = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    entry = owner.post(f"/patients/{pid}/record", {"kind": "note", "title": "x"}).json()
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert reception.get(f"/patients/{pid}/record").status_code == 403
    assert reception.get(f"/patients/{pid}/consents").status_code == 200
    other = Api(b["email"])
    assert other.get(f"/patients/{pid}/record").status_code == 404
    assert other.get(f"/patients/{pid}/activity").status_code == 404
    assert other.post(f"/patients/record/{entry['id']}/retract",
                      {"reason": "xato"}).status_code == 404


def test_list_shows_balance_only_to_those_who_may_see_money(a):
    owner = Api(a["email"])
    pid = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    service = owner.post("/services", {"name": "S", "price": "1000"}).json()["id"]
    owner.post("/invoices", {"patient_id": pid, "branch_id": a["branch"],
                             "lines": [{"service_id": service}]})
    assert float(owner.get("/patients").json()["items"][0]["balance"]) == 1000
    assistant = staff(owner, "assistant", "as@a.example.com")
    assert assistant.get("/patients").json()["items"][0]["balance"] is None
    for sort in ["name", "new", "card"]:
        assert owner.get("/patients", params={"sort": sort}).status_code == 200
    assert owner.get("/patients", params={"sort": "drop table"}).status_code == 422


def test_dashboard_blocks_follow_permissions(a):
    owner = Api(a["email"])
    full = owner.get("/dashboard").json()
    assert {"patients", "appointments", "money", "revenue", "low_stock", "lab"} <= set(full)
    assert len(full["revenue"]) == 14
    lab = staff(owner, "lab_employee", "l@a.example.com")
    assert set(lab.get("/dashboard").json()) == {"today", "lab"}
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert "revenue" not in reception.get("/dashboard").json()
