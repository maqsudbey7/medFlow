from concurrent.futures import ThreadPoolExecutor

from conftest import Api, patient_data


def test_phone_is_normalised_and_cards_are_sequential(a):
    api = Api(a["email"])
    first = api.post("/patients", patient_data(a["branch"], phone="90 123 45 67")).json()
    second = api.post("/patients",
                      patient_data(a["branch"], phone="901112233", first_name="Ali")).json()
    assert first["phone"] == "+998901234567"
    assert [first["card_number"], second["card_number"]] == [1, 2]


def test_invalid_input_is_rejected(a):
    api = Api(a["email"])
    for bad in [{"phone": "12345"}, {"phone": "+99890"}, {"birth_date": "2999-01-01"},
                {"last_name": "   "}, {"clinic_id": a["clinic"]}]:
        assert api.post("/patients", patient_data(a["branch"], **bad)).status_code == 422, bad


def test_duplicate_needs_confirmation(a):
    api = Api(a["email"])
    api.post("/patients", patient_data(a["branch"]))
    warning = api.post("/patients", patient_data(a["branch"]))
    assert warning.status_code == 409
    assert len(warning.json()["error"]["details"]["candidates"]) == 1
    assert api.post("/patients", patient_data(a["branch"], confirm_duplicate=True)).status_code == 201


def test_parallel_registration_creates_one_record(a):
    clients = [Api(a["email"]) for _ in range(4)]
    body = patient_data(a["branch"])
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda c: c.post("/patients", body).status_code, clients))
    assert codes == [201, 409, 409, 409]


def test_edit_is_versioned_and_audited(a):
    api = Api(a["email"])
    pid = api.post("/patients", patient_data(a["branch"])).json()["id"]
    body = {**patient_data(a["branch"], address="Toshkent"), "version": 1}
    assert api.put(f"/patients/{pid}", body).json()["version"] == 2
    stale = api.put(f"/patients/{pid}", body)
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "version_conflict"
    log = next(x for x in api.get("/audit-logs").json() if x["action"] == "patient.updated")
    assert log["details"]["changes"]["address"] == [None, "Toshkent"]


def test_search_and_archive(a):
    api = Api(a["email"])
    pid = api.post("/patients", patient_data(a["branch"])).json()["id"]
    for query in ["karim", "aziz karimov", "1234567", "1"]:
        assert api.get("/patients", params={"q": query}).json()["total"] == 1, query
    assert api.get("/patients", params={"q": "%"}).json()["total"] == 0
    assert api.post(f"/patients/{pid}/archive", {"archived": True, "version": 1}).status_code == 200
    assert api.get("/patients").json()["total"] == 0
    assert api.get("/patients", params={"archived": True}).json()["total"] == 1


def test_allergy_is_retracted_not_deleted_and_views_are_audited(a):
    api = Api(a["email"])
    pid = api.post("/patients", patient_data(a["branch"])).json()["id"]
    allergy = api.post(f"/patients/{pid}/allergies", {"substance": "Lidokain"}).json()
    url = f"/patients/{pid}/allergies/{allergy['id']}/retract"
    assert api.post(url, {"reason": "Xato kiritilgan"}).status_code == 200
    assert api.post(url, {"reason": "again"}).status_code == 404
    rows = api.get(f"/patients/{pid}/allergies").json()
    assert len(rows) == 1 and rows[0]["retracted_at"]
    actions = {x["action"] for x in api.get("/audit-logs").json()}
    assert {"medical.viewed", "medical.allergy_added", "medical.allergy_retracted"} <= actions
