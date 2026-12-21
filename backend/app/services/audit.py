"""Admin audit trail. Call audit() BEFORE the action's db.commit(), so the audit row and the
change are committed together (both or neither). Details carry ids, field names and enum values
only: never personal data, passwords, codes or free text typed by users."""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from ..models import AdminAuditLog, User


def audit(db: Session, actor: Optional[User], action: str, target_type: str, target_id: object = "", **detail) -> None:
    db.add(AdminAuditLog(actor_id=actor.id if actor else None, action=action[:64], target_type=target_type[:32],
                         target_id=str(target_id)[:64], detail_json=json.dumps(detail, default=str)[:2000]))
