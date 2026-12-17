"""Home page data. Every block is included only if the user's permission allows it,
and each query is limited to the branches of that permission."""
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from services.access import Principal
from services.operations import clinic_today
from utils.errors import forbidden
from utils.sql import rows, value


def overview(db: Session, principal: Principal, branch_id: uuid.UUID | None) -> dict:
    zone = value(db, "SELECT timezone FROM clinics WHERE id = :c", c=principal.clinic_id)
    today = clinic_today(db, principal)

    def scope(permission: str) -> dict:
        if branch_id and not principal.covers(permission, branch_id):
            raise forbidden("branch_not_allowed")
        allowed = principal.grants[permission]
        return {"all": allowed is None, "branches": list(allowed or []), "one": branch_id,
                "tz": zone, "today": today}

    def where(column: str) -> str:
        return (f"(:all OR {column} = ANY(:branches)) "
                f"AND (CAST(:one AS uuid) IS NULL OR {column} = :one)")

    def on(column: str) -> str:
        return f"({column} AT TIME ZONE :tz)::date"

    has = principal.grants.__contains__
    result: dict = {"today": today}

    if has("patients.view"):
        p = scope("patients.view")
        base = f"SELECT COUNT(*) FROM patients WHERE archived_at IS NULL AND {where('branch_id')}"
        result["patients"] = {
            "total": value(db, base, **p),
            "new_month": value(db, base + f" AND {on('created_at')} >= date_trunc('month', "
                                          "CAST(:today AS date))", **p)}

    if has("appointments.view"):
        p = scope("appointments.view")
        # A doctor without management duties sees their own day, not the whole clinic's.
        own = None if has("reports.view") or has("users.manage") else value(
            db, "SELECT id FROM doctors WHERE user_id = :u", u=principal.user_id)
        mine = " AND a.doctor_id = :own" if own else ""
        schedule = rows(db, f"""
            SELECT a.id, a.patient_id, a.status, p.last_name || ' ' || p.first_name AS patient,
                   u.full_name AS doctor, to_char(a.starts_at AT TIME ZONE :tz, 'HH24:MI') AS start,
                   to_char(a.ends_at AT TIME ZONE :tz, 'HH24:MI') AS end
            FROM appointments a JOIN patients p ON p.id = a.patient_id
            JOIN doctors d ON d.id = a.doctor_id JOIN users u ON u.id = d.user_id
            WHERE {on('a.starts_at')} = :today AND {where('a.branch_id')}{mine}
            ORDER BY a.starts_at""", own=own, **p)
        workload: dict[str, int] = {}
        for item in schedule:
            if item["status"] not in ("cancelled", "no_show"):
                workload[item["doctor"]] = workload.get(item["doctor"], 0) + 1
        result["appointments"] = {
            "own_only": bool(own), "schedule": schedule,
            "total": sum(1 for a in schedule if a["status"] != "cancelled"),
            "waiting": sum(1 for a in schedule if a["status"] == "arrived"),
            "cancelled": sum(1 for a in schedule if a["status"] == "cancelled"),
            "no_show": sum(1 for a in schedule if a["status"] == "no_show"),
            "workload": [{"doctor": k, "count": v} for k, v in
                         sorted(workload.items(), key=lambda x: -x[1])]}
        if has("patients.view"):
            result["tasks"] = rows(db, f"""
                SELECT t.id, t.patient_id, t.title, t.due_date,
                       p.last_name || ' ' || p.first_name AS patient
                FROM tasks t JOIN patients p ON p.id = t.patient_id
                WHERE t.done_at IS NULL AND t.due_date <= :today AND {where('p.branch_id')}
                ORDER BY t.due_date LIMIT 6""", **scope("patients.view"))

    if has("finance.view"):
        p = scope("finance.view")
        received = value(db, f"SELECT COALESCE(SUM(amount), 0) FROM payments "
                             f"WHERE {on('created_at')} = :today AND {where('branch_id')}", **p)
        refunded = value(db, f"SELECT COALESCE(SUM(amount), 0) FROM refunds "
                             f"WHERE {on('created_at')} = :today AND {where('branch_id')}", **p)
        debt = value(db, f"""
            SELECT COALESCE(SUM(i.total
              - (SELECT COALESCE(SUM(amount), 0) FROM payment_allocations a
                 WHERE a.invoice_id = i.id)
              + (SELECT COALESCE(SUM(amount), 0) FROM refunds r WHERE r.invoice_id = i.id)), 0)
            FROM invoices i WHERE i.voided_at IS NULL AND {where('i.branch_id')}""", **p)
        result["money"] = {"collected_today": received - refunded, "debt": debt}
        result["payments"] = rows(db, f"""
            SELECT pm.id, pm.patient_id, pm.amount, pm.method,
                   p.last_name || ' ' || p.first_name AS patient,
                   to_char(pm.created_at AT TIME ZONE :tz, 'DD.MM HH24:MI') AS time
            FROM payments pm JOIN patients p ON p.id = pm.patient_id
            WHERE {where('pm.branch_id')} ORDER BY pm.created_at DESC LIMIT 6""", **p)

    if has("reports.view"):
        p = {**scope("reports.view"), "from": today - timedelta(days=13)}
        daily = {r["day"]: r["amount"] for r in rows(db, f"""
            SELECT day, SUM(amount) AS amount FROM (
              SELECT {on('created_at')} AS day, amount FROM payments
              WHERE {where('branch_id')} AND {on('created_at')} >= :from
              UNION ALL
              SELECT {on('created_at')}, -amount FROM refunds
              WHERE {where('branch_id')} AND {on('created_at')} >= :from) x
            GROUP BY day""", **p)}
        result["revenue"] = [{"day": p["from"] + timedelta(days=i),
                              "amount": daily.get(p["from"] + timedelta(days=i), 0)}
                             for i in range(14)]

    if has("inventory.view"):
        result["low_stock"] = rows(db, f"""
            SELECT i.id, i.name, i.unit, i.min_quantity, COALESCE(SUM(m.quantity), 0) AS quantity
            FROM inventory_items i
            LEFT JOIN stock_movements m ON m.item_id = i.id AND {where('m.branch_id')}
            WHERE i.is_active GROUP BY i.id
            HAVING COALESCE(SUM(m.quantity), 0) <= i.min_quantity
            ORDER BY i.name LIMIT 6""", **scope("inventory.view"))

    if has("lab.view"):
        result["lab"] = rows(db, f"""
            SELECT o.id, o.patient_id, o.due_date, o.status, o.description,
                   p.last_name || ' ' || p.first_name AS patient, o.due_date < :today AS late
            FROM lab_orders o JOIN patients p ON p.id = o.patient_id
            WHERE o.status IN ('ordered','in_progress','received') AND {where('o.branch_id')}
            ORDER BY o.due_date LIMIT 6""", **scope("lab.view"))

    if has("audit.view") and principal.grants["audit.view"] is None and not branch_id:
        result["activity"] = rows(db, """
            SELECT l.id, l.action, u.full_name AS user_name,
                   to_char(l.created_at AT TIME ZONE :tz, 'DD.MM HH24:MI') AS time
            FROM audit_logs l LEFT JOIN users u ON u.id = l.user_id
            WHERE l.action NOT IN ('medical.viewed', 'auth.login', 'auth.logout')
            ORDER BY l.created_at DESC LIMIT 8""", tz=zone)
    return result
