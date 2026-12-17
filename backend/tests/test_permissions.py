from conftest import PASSWORD, Api, patient_data, staff


def _second_branch(owner: Api) -> str:
    return owner.post("/branches", {"name": "Second"}).json()["id"]


def test_receptionist_cannot_read_medical_data_or_manage_users(a):
    owner = Api(a["email"])
    pid = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    reception = staff(owner, "receptionist", "r@a.example.com")
    assert reception.get(f"/patients/{pid}").status_code == 200
    assert reception.get(f"/patients/{pid}/allergies").status_code == 403
    assert reception.get("/users").status_code == 403
    assert reception.get("/audit-logs").status_code == 403


def test_branch_restriction(a):
    owner = Api(a["email"])
    second = _second_branch(owner)
    pid = owner.post("/patients", patient_data(a["branch"])).json()["id"]
    dentist = staff(owner, "dentist", "d@a.example.com", branch_id=second)
    assert dentist.get(f"/patients/{pid}").status_code == 404
    assert dentist.get(f"/patients/{pid}/allergies").status_code == 404
    assert dentist.get("/patients").json()["total"] == 0
    assert dentist.post("/patients", patient_data(a["branch"], phone="901112233")).status_code == 403
    # a duplicate warning must not reveal a patient of another branch
    response = dentist.post("/patients", patient_data(second))
    assert response.json()["error"]["details"] == {"candidates": [], "hidden_matches": 1}


def test_admin_cannot_escalate(a):
    owner = Api(a["email"])
    admin = staff(owner, "admin", "adm@a.example.com")
    roles = {r["code"]: r["id"] for r in owner.get("/roles").json()}
    response = admin.post("/users", {"email": "o2@a.example.com", "full_name": "X",
                                     "password": PASSWORD,
                                     "assignments": [{"role_id": roles["owner"]}]})
    assert response.json()["error"]["code"] == "cannot_grant_more_than_own"
    assert admin.put(f"/roles/{roles['admin']}/permissions", {"permissions": []}).status_code == 403
    assert admin.put(f"/users/{owner.me['user']['id']}/status", {"is_active": False}).status_code == 403


def test_branch_admin_cannot_grant_clinic_wide_access(a):
    owner = Api(a["email"])
    second = _second_branch(owner)
    admin = staff(owner, "admin", "adm@a.example.com", branch_id=second)
    role = next(r["id"] for r in owner.get("/roles").json() if r["code"] == "receptionist")
    body = {"email": "x@a.example.com", "full_name": "X", "password": PASSWORD,
            "assignments": [{"role_id": role, "branch_id": None}]}
    assert admin.post("/users", body).status_code == 403
    body["assignments"][0]["branch_id"] = second
    assert admin.post("/users", body).status_code == 201


def test_owner_can_reconfigure_a_role(a):
    owner = Api(a["email"])
    reception = staff(owner, "receptionist", "r@a.example.com")
    roles = {r["code"]: r["id"] for r in owner.get("/roles").json()}
    assert owner.put(f"/roles/{roles['receptionist']}/permissions",
                     {"permissions": ["patients.view"]}).status_code == 200
    assert reception.post("/patients", patient_data(a["branch"])).status_code == 403
    assert owner.put(f"/roles/{roles['owner']}/permissions", {"permissions": []}).status_code == 400
