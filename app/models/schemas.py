from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, Enum):
    admin = "admin"
    analyst = "analyst"
    operator = "operator"


class Channel(str, Enum):
    voice = "voice"
    sms = "sms"
    whatsapp = "whatsapp"


class ConversationStatus(str, Enum):
    active = "active"
    waiting = "waiting"
    escalated = "escalated"
    closed = "closed"


class MessageDirection(str, Enum):
    inbound = "inbound"
    outbound = "outbound"


class UserCreate(BaseModel):
    email: str
    full_name: str
    role: Role = Role.operator
    password: str = Field(min_length=12)


class UserRead(BaseModel):
    id: str
    email: str
    full_name: str
    role: Role
    created_at: datetime


class UserLogin(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    expires_in: int


class AuthenticatedUser(BaseModel):
    id: str
    email: str
    role: Role
    token_id: str


class ConversationCreate(BaseModel):
    customer_id: str
    channel: Channel
    customer_name: str | None = None
    customer_contact: str | None = None
    language: str = "en"


class ConversationRead(ConversationCreate):
    id: str
    status: ConversationStatus
    created_at: datetime
    last_active_at: datetime
    handoff_required: bool = False


class MessageCreate(BaseModel):
    content: str
    direction: MessageDirection = MessageDirection.inbound
    metadata: dict[str, Any] = Field(default_factory=dict)


class MessageRead(MessageCreate):
    id: str
    conversation_id: str
    created_at: datetime


class VoiceEvent(BaseModel):
    customer_id: str
    transcript: str
    language: str = "en"
    call_id: str = Field(default_factory=lambda: str(uuid4()))


class CustomerMessageRequest(BaseModel):
    customer_id: str
    channel: Channel
    content: str
    customer_name: str | None = None
    customer_contact: str | None = None
    language: str = "en"


class CustomerMessageResponse(BaseModel):
    conversation: ConversationRead
    result: dict[str, Any]


class DashboardSummary(BaseModel):
    total_conversations: int
    active_conversations: int
    escalations: int
    messages_today: int
    channel_breakdown: dict[str, int]


class AuditLogRecord(BaseModel):
    id: str
    actor: str
    action: str
    entity_type: str
    entity_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
