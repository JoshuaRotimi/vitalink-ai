from uuid import uuid4

from app.models.schemas import AuditLogRecord
from app.repositories.postgres_repository import PostgresRepository


class AuditService:
    def __init__(self, repository: PostgresRepository) -> None:
        self.repository = repository

    def log(self, actor: str, action: str, entity_type: str, entity_id: str, payload: dict) -> None:
        self.repository.write_audit_log(
            AuditLogRecord(
                id=str(uuid4()),
                actor=actor,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                payload=payload,
            )
        )
