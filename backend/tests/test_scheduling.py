from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from conftest import Api, owner_engine, patient_data, staff

# A Monday at least a week ahead, so "not in the past" always holds.
MONDAY = date.today() + timedelta(days=14 - date.today().weekday())


def at(time: str, day: date = MONDAY) -> str:
    return f"{day.isoformat()}T{time}"


class World:
    def __init__(self, clinic: dict, buffer_min: int = 0):
        self.branch = clinic["branch"]
        self.owner = Api(clinic["email"])
        doctor = self.owner.post("/doctors", {"user_id": self.owner.me["user"]["id"],
                                              "buffer_min": buffer_min})
        assert doctor.status_code == 201, doctor.text
        self.doctor = doctor.json()["id"]
        self.set_hours([{"weekday": 0, "start_time": "09:00", "end_time": "13:00"},
                        {"weekday": 0, "start_time": "14:00", "end_time": "18:00"}])
        self.patient = self.add_patient("901110001")

    def set_hours(self, intervals, branch=None):
        return self.owner.put(f"/doctors/{self.doctor}/schedule",
                              {"branch_id": branch or self.branch, "intervals": intervals})

    def add_patient(self, phone: str) -> str:
        return self.owner.post("/patients", patient_data(
            self.branch, phone=phone, first_name=f"P{phone}")).json()["id"]

    def body(self, time="10:00", **extra) -> dict:
        return {"branch_id": self.branch, "patient_id": self.patient, "doctor_id": self.doctor,
                "starts_at": at(time), "duration_min": 30, **extra}

    def book(self, time="10:00", api=None, **extra):
        return (api or self.owner).post("/appointments", self.body(time, **extra))


def code(response) -> str:
    return response.json()["error"]["code"]


@pytest.fixture
def w(a):
    return World(a)


def test_times_are_clinic_local(w):
    created = w.book("10:00").json()
    assert (created["start"], created["end"], created["date"]) == ("10:00", "10:30",
                                                                  MONDAY.isoformat())
    with owner_engine.connect() as c:  # Asia/Tashkent is UTC+5
        stored = c.execute(text("SELECT starts_at AT TIME ZONE 'UTC' FROM appointments")).scalar()
    assert stored.hour == 5


def test_doctor_cannot_be_double_booked_but_back_to_back_is_fine(w):
    assert w.book("10:00").status_code == 201
    other = w.add_patient("901110002")
    assert code(w.book("10:15", patient_id=other)) == "doctor_busy"
    assert w.book("10:30", patient_id=other).status_code == 201


def test_buffer_blocks_the_doctor_in_both_directions(a):
    w = World(a, buffer_min=10)
    assert w.book("10:00").status_code == 201
    other = w.add_patient("901110002")
    assert code(w.book("10:30", patient_id=other)) == "doctor_busy"
    assert code(w.book("09:25", patient_id=other)) == "doctor_busy"
    assert w.book("10:40", patient_id=other).status_code == 201


def test_room_and_patient_conflicts(w):
    second_user = staff(w.owner, "dentist", "d@a.example.com")
    second = w.owner.post("/doctors", {"user_id": second_user.me["user"]["id"]}).json()["id"]
    w.owner.put(f"/doctors/{second}/schedule", {"branch_id": w.branch, "intervals": [
        {"weekday": 0, "start_time": "09:00", "end_time": "18:00"}]})
    room = w.owner.post("/rooms", {"branch_id": w.branch, "name": "1-xona"}).json()["id"]
    assert w.book("10:00", room_id=room).status_code == 201
    other = w.add_patient("901110002")
    assert code(w.book("10:00", doctor_id=second, patient_id=other, room_id=room)) == "room_busy"
    assert code(w.book("10:00", doctor_id=second)) == "patient_busy"


def test_parallel_requests_get_exactly_one_slot(w, a):
    clients = [Api(a["email"]) for _ in range(5)]
    bodies = [w.body("11:00", patient_id=w.add_patient(f"90222000{i}")) for i in range(5)]
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(lambda pair: pair[0].post("/appointments", pair[1]),
                                zip(clients, bodies)))
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409, 409]


def test_working_hours_break_and_override(w):
    assert code(w.book("13:15")) == "outside_working_hours"  # lunch break
    assert code(w.book("12:45")) == "outside_working_hours"  # runs into the break
    reception = staff(w.owner, "receptionist", "r@a.example.com")
    refused = w.book("19:00", api=reception, override_hours=True)
    assert code(refused) == "outside_working_hours"
    assert refused.json()["error"]["details"]["can_override"] is False
    assert w.book("19:00", override_hours=True).status_code == 201


def test_time_off_reports_affected_bookings_and_blocks_new_ones(w):
    assert w.book("10:00").status_code == 201
    added = w.owner.post(f"/doctors/{w.doctor}/time-off",
                         {"starts_at": at("09:00"), "ends_at": at("18:00")}).json()
    assert added["affected_appointments"] == 1
    other = w.add_patient("901110002")
    assert code(w.book("15:00", patient_id=other)) == "doctor_away"
    assert w.owner.post(f"/time-off/{added['id']}/cancel").status_code == 204
    assert w.book("15:00", patient_id=other).status_code == 201


def test_schedule_intervals_cannot_overlap(w):
    response = w.set_hours([{"weekday": 1, "start_time": "09:00", "end_time": "12:00"},
                            {"weekday": 1, "start_time": "11:00", "end_time": "15:00"}])
    assert code(response) == "schedule_overlap"
    second = w.owner.post("/branches", {"name": "Second"}).json()["id"]
    response = w.set_hours([{"weekday": 0, "start_time": "12:00", "end_time": "15:00"}], second)
    assert code(response) == "schedule_overlap"  # cannot be in two branches at once


def test_cancel_needs_reason_and_frees_the_slot(w):
    item = w.book("10:00").json()
    url = f"/appointments/{item['id']}/status"
    assert code(w.owner.post(url, {"status": "cancelled", "version": 1})) == "reason_required"
    done = w.owner.post(url, {"status": "cancelled", "version": 1, "reason": "Bemor so'radi"})
    assert done.json()["status"] == "cancelled"
    assert code(w.owner.post(url, {"status": "confirmed", "version": 2})) == "invalid_status_change"
    assert w.book("10:00").status_code == 201


def test_future_visit_cannot_be_completed_or_marked_no_show(w):
    item = w.book("10:00").json()
    url = f"/appointments/{item['id']}/status"
    for status in ["arrived", "no_show"]:
        assert code(w.owner.post(url, {"status": status, "version": 1})) == "too_early"
    assert code(w.owner.post(url, {"status": "completed", "version": 1})) == "invalid_status_change"


def test_reschedule_is_versioned_checked_and_recorded(w):
    first = w.book("10:00").json()
    other = w.add_patient("901110002")
    assert w.book("11:00", patient_id=other).status_code == 201
    url = f"/appointments/{first['id']}"
    assert w.owner.post(f"{url}/status", {"status": "confirmed", "version": 1}).status_code == 200
    move = {"doctor_id": w.doctor, "duration_min": 30, "version": 2}
    assert code(w.owner.post(f"{url}/reschedule", {**move, "starts_at": at("11:00")})) \
        == "doctor_busy"
    moved = w.owner.post(f"{url}/reschedule", {**move, "starts_at": at("10:15")}).json()
    assert (moved["start"], moved["status"], moved["version"]) == ("10:15", "scheduled", 3)
    assert code(w.owner.post(f"{url}/reschedule", {**move, "starts_at": at("15:00")})) \
        == "version_conflict"
    steps = [h["status"] for h in w.owner.get(f"{url}/history").json()]
    assert steps == ["scheduled", "confirmed", "scheduled"]


def test_invalid_times_are_rejected(w):
    for bad in ["2020-01-06T10:00", at("10:02"), at("10:00") + "+00:00"]:
        response = w.owner.post("/appointments", w.body(starts_at=bad))
        assert response.status_code in (400, 422), bad


def test_other_clinic_cannot_see_or_use_anything(a, b):
    mine, other = World(a), World(b)
    item = mine.book("10:00").json()
    day = {"date_from": MONDAY.isoformat()}
    assert other.owner.get("/appointments", params=day).json() == []
    assert [d["id"] for d in other.owner.get("/doctors").json()] == [other.doctor]
    status = {"status": "confirmed", "version": 1}
    assert other.owner.post(f"/appointments/{item['id']}/status", status).status_code == 404
    assert other.owner.get(f"/appointments/{item['id']}/history").status_code == 404
    assert other.book(patient_id=mine.patient).status_code == 404
    assert code(other.book(doctor_id=mine.doctor)) == "invalid_doctor"
    assert other.owner.get("/appointments", params={"patient_id": mine.patient}).status_code == 404


def test_branch_limited_staff_and_read_only_roles(w):
    second = w.owner.post("/branches", {"name": "Second"}).json()["id"]
    assert w.book("10:00").status_code == 201
    outsider = staff(w.owner, "receptionist", "r2@a.example.com", branch_id=second)
    assert outsider.get("/appointments", params={"date_from": MONDAY.isoformat()}).json() == []
    assert w.book("15:00", api=outsider).status_code == 403
    assistant = staff(w.owner, "assistant", "as@a.example.com")
    assert w.book("15:00", api=assistant).status_code == 403
    assert assistant.post("/rooms", {"branch_id": w.branch, "name": "x"}).status_code == 403
