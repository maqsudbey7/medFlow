import uuid

from sqlalchemy.orm import Session

from models import AuditLog


def record(db: Session, actor, action: str, entity_type: str,
           entity_id: uuid.UUID | None = None, **details) -> None:
    """Add to the current transaction so the change and its audit row commit together."""
    db.add(AuditLog(clinic_id=actor.clinic_id, user_id=actor.user_id, action=action,
                    entity_type=entity_type, entity_id=entity_id, details=details, ip=actor.ip))
