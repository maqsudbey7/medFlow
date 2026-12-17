import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import Api, patient_data
from database import engine

SET_TENANT = text("SELECT set_config('app.clinic_id', :c, true)")


def test_api_never_crosses_clinics(a, b):
    owner_a, owner_b = Api(a["email"]), Api(b["email"])
    pid = owner_a.post("/patients", patient_data(a["branch"])).json()["id"]
    assert owner_b.get(f"/patients/{pid}").status_code == 404
    assert owner_b.get(f"/patients/{pid}/allergies").status_code == 404
    body = {**patient_data(b["branch"]), "version": 1}
    assert owner_b.put(f"/patients/{pid}", body).status_code == 404
    assert owner_b.get("/patients", params={"q": "Karimov"}).json()["total"] == 0
    assert owner_b.get("/dashboard").json()["patients"]["total"] == 0
    assert owner_b.get("/dashboard").json()["appointments"]["schedule"] == []
    assert [x["id"] for x in owner_b.get("/branches").json()] == [b["branch"]]
    assert all(u["email"] == b["email"] for u in owner_b.get("/users").json())
    assert all(log["entity_id"] != pid for log in owner_b.get("/audit-logs").json())


def test_foreign_ids_in_payloads_are_rejected(a, b):
    owner_a = Api(a["email"])
    assert owner_a.post("/patients", patient_data(b["branch"])).status_code == 400
    foreign_role = Api(b["email"]).get("/roles").json()[0]["id"]
    response = owner_a.post("/users", {
        "email": "z@a.example.com", "full_name": "Z", "password": "Long-enough-pass",
        "assignments": [{"role_id": foreign_role}]})
    assert response.status_code == 400


def test_rls_hides_everything_without_a_tenant(a):
    Api(a["email"]).post("/patients", patient_data(a["branch"]))
    with engine.connect() as c:
        for table in ["clinics", "branches", "users", "patients", "sessions", "audit_logs"]:
            assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0, table


def test_rls_blocks_raw_sql_across_clinics(a, b):
    Api(a["email"]).post("/patients", patient_data(a["branch"]))
    with engine.begin() as c:
        c.execute(SET_TENANT, {"c": b["clinic"]})
        assert c.execute(text("SELECT count(*) FROM patients")).scalar() == 0
        assert c.execute(text("UPDATE patients SET last_name='x'")).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"), engine.begin() as c:
        c.execute(SET_TENANT, {"c": b["clinic"]})
        c.execute(text("INSERT INTO branches (id, clinic_id, name) "
                       "VALUES (gen_random_uuid(), :a, 'x')"), {"a": a["clinic"]})


@pytest.mark.parametrize("statement", [
    "DELETE FROM patients", "DELETE FROM audit_logs", "UPDATE audit_logs SET action='x'",
])
def test_application_role_cannot_destroy_history(a, statement):
    with pytest.raises(DBAPIError, match="permission denied|нет доступа"), engine.begin() as c:
        c.execute(SET_TENANT, {"c": a["clinic"]})
        c.execute(text(statement))


def test_application_role_has_no_superpowers():
    with engine.connect() as c:
        row = c.execute(text("SELECT rolsuper, rolbypassrls FROM pg_roles "
                             "WHERE rolname = current_user")).one()
        assert tuple(row) == (False, False)
