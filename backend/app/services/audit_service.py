"""Append-only, hash-chained audit log.

Think of a sealed register: every row contains the hash ("fingerprint") of the row
before it. If someone edits or removes a row, the fingerprints stop matching.
"""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import AuditLog, User
from app.utils.hashing import canonical_json, sha256_text
from app.utils.time import utc_now

_POSTGRES_LOCK_ID = 7_406_001  # any fixed number; keeps the chain in order


def _record_hash(row: AuditLog) -> str:
    content = {
        "id": str(row.id),
        "sequence_no": row.sequence_no,
        "actor_id": str(row.actor_id) if row.actor_id else None,
        "actor_type": row.actor_type,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": str(row.entity_id),
        "hackathon_id": str(row.hackathon_id) if row.hackathon_id else None,
        "details": row.details,
        "created_at": row.created_at.isoformat(),
    }
    return sha256_text((row.prev_hash or "") + canonical_json(content))


def record(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    *,
    actor: User | None = None,
    hackathon_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add one audit row inside the caller's transaction, so both are saved or neither is.

    `details` must hold only plain JSON values, and never keys, tokens or documents.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _POSTGRES_LOCK_ID})
    previous = db.scalar(select(AuditLog).order_by(AuditLog.sequence_no.desc()).limit(1))
    row = AuditLog(
        id=uuid.uuid4(),
        sequence_no=previous.sequence_no + 1 if previous else 1,
        actor_id=actor.id if actor else None,
        actor_type="user" if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        hackathon_id=hackathon_id,
        details=details or {},
        created_at=utc_now(),
        prev_hash=previous.record_hash if previous else None,
    )
    row.record_hash = _record_hash(row)
    db.add(row)
    db.flush()


@dataclass
class ChainReport:
    ok: bool
    records_checked: int
    first_broken_sequence_no: int | None = None


def verify_chain(db: Session) -> ChainReport:
    """Recalculate every hash in order and report the first row that does not fit."""
    expected_number, prev_hash = 1, None
    for row in db.scalars(select(AuditLog).order_by(AuditLog.sequence_no)):
        intact = (
            row.sequence_no == expected_number
            and row.prev_hash == prev_hash
            and row.record_hash == _record_hash(row)
        )
        if not intact:
            return ChainReport(False, expected_number - 1, expected_number)
        expected_number, prev_hash = expected_number + 1, row.record_hash
    return ChainReport(True, expected_number - 1)
