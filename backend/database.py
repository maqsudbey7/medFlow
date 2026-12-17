import uuid

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def _apply_tenant(connection, clinic_id: uuid.UUID) -> None:
    # Transaction-local (third argument true): never leaks to the next pooled request.
    connection.execute(text("SELECT set_config('app.clinic_id', :c, true)"), {"c": str(clinic_id)})


@event.listens_for(Session, "after_begin")
def _set_tenant_on_begin(session, transaction, connection):
    clinic_id = session.info.get("clinic_id")
    if clinic_id:
        _apply_tenant(connection, clinic_id)


def bind_tenant(db: Session, clinic_id: uuid.UUID) -> None:
    """Scope every following statement of this session to one clinic (enforced by RLS)."""
    db.info["clinic_id"] = clinic_id
    if db.in_transaction():
        _apply_tenant(db.connection(), clinic_id)


def get_db():
    with SessionLocal() as db:
        yield db
