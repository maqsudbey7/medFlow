"""Small helpers for explicit, parameterised SQL.

Table and column names always come from code, never from a request. Tenant filtering is done by
row level security; insert() stamps the clinic so the WITH CHECK policy passes.
"""
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from utils.errors import not_found


def rows(db: Session, sql: str, **params) -> list[dict]:
    return [dict(r) for r in db.execute(text(sql), params).mappings()]


def row(db: Session, sql: str, **params) -> dict | None:
    found = db.execute(text(sql), params).mappings().first()
    return dict(found) if found else None


def value(db: Session, sql: str, **params):
    return db.execute(text(sql), params).scalar()


def must(db: Session, table: str, row_id: uuid.UUID, lock: bool = False) -> dict:
    found = row(db, f"SELECT * FROM {table} WHERE id = :id{' FOR UPDATE' if lock else ''}",
                id=row_id)
    if not found:
        raise not_found()
    return found


def insert(db: Session, table: str, principal, **values) -> dict:
    values = {"id": uuid.uuid4(), "clinic_id": principal.clinic_id, **values}
    columns = ", ".join(values)
    binds = ", ".join(f":{name}" for name in values)
    return row(db, f"INSERT INTO {table} ({columns}) VALUES ({binds}) RETURNING *", **values)


def update(db: Session, table: str, row_id: uuid.UUID, **values) -> dict:
    assignments = ", ".join(f"{name} = :{name}" for name in values)
    return row(db, f"UPDATE {table} SET {assignments} WHERE id = :row_id RETURNING *",
               row_id=row_id, **values)
