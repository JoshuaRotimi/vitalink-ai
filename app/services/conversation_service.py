from uuid import uuid4

from app.models.schemas import (
    ConversationCreate,
    ConversationRead,
    CustomerMessageRequest,
    CustomerMessageResponse,
    MessageCreate,
    MessageDirection,
    MessageRead,
)
from app.repositories.postgres_repository import PostgresRepository
from app.services.audit_service import AuditService
from app.services.semantic_kernel_service import SemanticKernelService


class ConversationService:
    def __init__(
        self,
        repository: PostgresRepository,
        audit_service: AuditService,
        kernel_service: SemanticKernelService,
    ) -> None:
        self.repository = repository
        self.audit_service = audit_service
        self.kernel_service = kernel_service

    def create_conversation(self, payload: ConversationCreate, actor: str) -> ConversationRead:
        conversation = self.repository.create_conversation(str(uuid4()), payload)
        self.audit_service.log(
            actor=actor,
            action="conversation.created",
            entity_type="conversation",
            entity_id=conversation.id,
            payload=payload.model_dump(),
        )
        return conversation

    def get_or_create_customer_conversation(
        self,
        payload: ConversationCreate,
        actor: str,
    ) -> ConversationRead:
        existing = self.repository.get_latest_customer_conversation(
            customer_id=payload.customer_id,
            channel=payload.channel,
        )
        if existing is not None:
            return existing
        return self.create_conversation(payload, actor=actor)

    async def handle_inbound_message(
        self,
        conversation_id: str,
        payload: MessageCreate,
        actor: str,
    ) -> dict:
        conversation = self.repository.get_conversation(conversation_id)
        if conversation is None:
            raise ValueError("Conversation not found.")

        inbound = self.repository.add_message(str(uuid4()), conversation_id, payload)
        history = self.repository.list_customer_messages(conversation.customer_id)
        needs_handoff = self._requires_handoff(payload.content)
        self.repository.mark_handoff(conversation_id, needs_handoff)

        response_text = await self.kernel_service.generate_response(
            conversation=conversation,
            history=history,
            latest_message=payload.content,
        )
        outbound = self.repository.add_message(
            str(uuid4()),
            conversation_id,
            MessageCreate(
                content=response_text,
                direction=MessageDirection.outbound,
                metadata={"generated_by": "semantic-kernel"},
            ),
        )

        self.audit_service.log(
            actor=actor,
            action="message.processed",
            entity_type="conversation",
            entity_id=conversation_id,
            payload={
                "inbound_id": inbound.id,
                "outbound_id": outbound.id,
                "handoff_required": needs_handoff,
            },
        )

        return {
            "conversation_id": conversation_id,
            "customer_id": conversation.customer_id,
            "handoff_required": needs_handoff,
            "memory_messages_used": len(history),
            "inbound": inbound.model_dump(),
            "reply": outbound.model_dump(),
        }

    @staticmethod
    def _requires_handoff(text: str) -> bool:
        lowered = text.lower()
        triggers = ("human", "agent", "complaint", "refund", "angry", "cancel")
        return any(trigger in lowered for trigger in triggers)

    async def handle_customer_message(
        self,
        payload: CustomerMessageRequest,
        actor: str,
    ) -> CustomerMessageResponse:
        conversation = self.get_or_create_customer_conversation(
            ConversationCreate(
                customer_id=payload.customer_id,
                channel=payload.channel,
                customer_name=payload.customer_name,
                customer_contact=payload.customer_contact,
                language=payload.language,
            ),
            actor=actor,
        )
        result = await self.handle_inbound_message(
            conversation_id=conversation.id,
            payload=MessageCreate(
                content=payload.content,
                metadata={"source": "customer-ui", "channel": payload.channel.value},
            ),
            actor=actor,
        )
        refreshed_conversation = self.repository.get_conversation(conversation.id)
        if refreshed_conversation is None:
            raise ValueError("Conversation not found after message handling.")
        return CustomerMessageResponse(
            conversation=refreshed_conversation,
            result=result,
        )
