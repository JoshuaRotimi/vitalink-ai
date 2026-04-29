from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.security import require_role
from app.models.schemas import (
    AuthenticatedUser,
    Channel,
    ConversationCreate,
    CustomerMessageRequest,
    CustomerMessageResponse,
    MessageCreate,
    Role,
    TokenResponse,
    UserCreate,
    UserLogin,
    VoiceEvent,
)
from app.services.analytics_service import AnalyticsService
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.conversation_service import ConversationService
from app.services.semantic_kernel_service import SemanticKernelService
from app.repositories.postgres_repository import PostgresRepository

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

repository = PostgresRepository()
audit_service = AuditService(repository)
kernel_service = SemanticKernelService()
conversation_service = ConversationService(repository, audit_service, kernel_service)
analytics_service = AnalyticsService(repository)
auth_service = AuthService(repository)


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: UserLogin) -> TokenResponse:
    """Public endpoint — exchange email + password for a JWT."""
    return auth_service.login(payload)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        name="dashboard.html",
        context={"request": request, "title": "Admin Dashboard"},
    )


@router.post("/public/customer/messages", response_model=CustomerMessageResponse)
async def customer_message(payload: CustomerMessageRequest) -> CustomerMessageResponse:
    return await conversation_service.handle_customer_message(
        payload=payload,
        actor=f"customer:{payload.customer_id}",
    )


@router.post("/api/users")
def create_user(
    payload: UserCreate,
    current_user: AuthenticatedUser = Depends(require_role(Role.admin)),
) -> dict:
    user = repository.create_user(str(uuid4()), payload)
    audit_service.log(
        actor=current_user.email,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        payload=user.model_dump(mode="json"),
    )
    return user.model_dump()


@router.get("/api/users")
def list_users(
    current_user: AuthenticatedUser = Depends(require_role(Role.admin, Role.analyst)),
) -> list[dict]:
    _ = current_user
    return [user.model_dump() for user in repository.list_users()]


@router.post("/api/conversations")
def create_conversation(
    payload: ConversationCreate,
    current_user: AuthenticatedUser = Depends(require_role(Role.admin, Role.operator)),
) -> dict:
    conversation = conversation_service.create_conversation(payload, actor=current_user.email)
    return conversation.model_dump()


@router.post("/api/conversations/{conversation_id}/messages")
async def handle_message(
    conversation_id: str,
    payload: MessageCreate,
    current_user: AuthenticatedUser = Depends(require_role(Role.admin, Role.operator)),
) -> dict:
    try:
        return await conversation_service.handle_inbound_message(
            conversation_id=conversation_id,
            payload=payload,
            actor=current_user.email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/webhooks/voice/events")
async def voice_event(
    payload: VoiceEvent,
    current_user: AuthenticatedUser = Depends(require_role(Role.admin, Role.operator)),
) -> dict:
    conversation = conversation_service.create_conversation(
        ConversationCreate(
            customer_id=payload.customer_id,
            channel=Channel.voice,
            customer_contact=payload.call_id,
            language=payload.language,
        ),
        actor=current_user.email,
    )
    result = await conversation_service.handle_inbound_message(
        conversation_id=conversation.id,
        payload=MessageCreate(content=payload.transcript),
        actor=current_user.email,
    )
    return {
        "call_id": payload.call_id,
        "conversation": conversation.model_dump(),
        "result": result,
    }


@router.get("/api/dashboard/summary")
def dashboard_summary(
    current_user: AuthenticatedUser = Depends(require_role(Role.admin, Role.analyst)),
) -> dict:
    _ = current_user
    return analytics_service.dashboard_summary().model_dump()
