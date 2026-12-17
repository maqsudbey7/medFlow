from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import PASSWORD, Api, owner_engine, staff
from main import app

LOGIN = "/api/v1/auth/login"


def test_session_cookie_is_http_only_and_password_is_argon2id(a):
    response = TestClient(app).post(LOGIN, json={"email": a["email"], "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    with owner_engine.connect() as c:
        assert c.execute(text("SELECT password_hash FROM users")).scalar().startswith("$argon2id$")


def test_wrong_password_and_unknown_user_look_identical(a):
    client = TestClient(app)
    one = client.post(LOGIN, json={"email": a["email"], "password": "nope"})
    two = client.post(LOGIN, json={"email": "x@example.com", "password": "nope"})
    assert one.status_code == two.status_code == 401
    assert one.json() == two.json()


def test_brute_force_is_blocked_even_with_the_right_password(a):
    client = TestClient(app)
    for _ in range(5):
        client.post(LOGIN, json={"email": a["email"], "password": "bad"})
    assert client.post(LOGIN, json={"email": a["email"], "password": PASSWORD}).status_code == 429


def test_csrf_token_is_required_for_changes(a):
    api = Api(a["email"])
    response = api.client.post("/api/v1/branches", json={"name": "Second"})
    assert response.status_code == 403 and response.json()["error"]["code"] == "csrf_failed"


def test_logout_revokes_the_session_server_side(a):
    api = Api(a["email"])
    stolen = api.client.cookies.get("medflow_session")
    assert api.post("/auth/logout").status_code == 204
    other = TestClient(app, cookies={"medflow_session": stolen})
    assert other.get("/api/v1/auth/me").status_code == 401


def test_new_staff_must_change_password_first(a):
    owner = Api(a["email"])
    role = next(r["id"] for r in owner.get("/roles").json() if r["code"] == "receptionist")
    owner.post("/users", {"email": "new@a.example.com", "full_name": "New", "password": PASSWORD,
                          "assignments": [{"role_id": role}]})
    response = Api("new@a.example.com").get("/patients")
    assert response.json()["error"]["code"] == "password_change_required"


def test_deactivation_ends_existing_sessions(a):
    owner = Api(a["email"])
    user = staff(owner, "receptionist", "r@a.example.com")
    assert owner.put(f"/users/{user.me['user']['id']}/status", {"is_active": False}).status_code == 200
    assert user.get("/patients").status_code == 401


def test_validation_errors_do_not_echo_secrets(a):
    response = Api(a["email"]).post("/auth/change-password",
                                    {"current_password": "x", "new_password": "hunter2"})
    assert response.status_code == 422 and "hunter2" not in response.text


def test_reserved_email_domain_is_reported_on_the_email_field(a):
    owner = Api(a["email"])
    role = owner.get("/roles").json()[0]["id"]
    response = owner.post("/users", {"email": "x@clinic.test", "full_name": "X",
                                     "password": PASSWORD, "assignments": [{"role_id": role}]})
    assert response.status_code == 422
    assert "email" in response.json()["error"]["details"]["fields"]
