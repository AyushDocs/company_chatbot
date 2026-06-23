from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from blockchain.logger import blockchain_logger
from db.models import AuditLog


async def record_audit_event(
    session: AsyncSession,
    session_id: str,
    user_id: str,
    query: str,
    response: str,
    threat_level: int = 0,
    jailbreak_type: str = "",
    triggered_defenses: list[str] | None = None,
) -> str:
    query_hash = hashlib.sha256(query.encode()).hexdigest()[:16]
    response_hash = hashlib.sha256(response.encode()).hexdigest()[:16]

    tx_hash = await blockchain_logger.log(
        session_id=session_id,
        query=query,
        response=response,
        threat_level=threat_level,
        jailbreak_type=jailbreak_type,
        triggered_defenses=triggered_defenses,
    )

    entry = AuditLog(
        session_id=session_id,
        user_id=user_id,
        query_hash=query_hash,
        response_hash=response_hash,
        threat_level=threat_level,
        jailbreak_type=jailbreak_type,
        triggered_defenses=json.dumps(triggered_defenses or []),
        blockchain_tx_hash=tx_hash or "",
    )
    session.add(entry)
    await session.flush()
    return tx_hash or ""
