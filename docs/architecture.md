# Architecture Notes

## Product framing

This solution is best positioned as an omnichannel customer communication platform for service desks, customer care teams, utilities, banks, logistics operations, and telco support environments.

## Enterprise architecture

### Channel layer

- Voice calls via Azure Communication Services
- SMS via Azure Communication Services or Twilio
- WhatsApp via approved provider integration

### Application layer

- FastAPI gateway for API and webhook handling
- Conversation orchestration service
- User and role management service
- Dashboard and analytics service
- Audit logging service

### AI layer

- Azure OpenAI for response generation, summarization, classification, and translation
- Semantic Kernel for:
  - prompt orchestration
  - plugin/tool calling
  - memory shaping
  - escalation workflows
  - cross-channel continuity

### Data layer

- Local demo: SQLite
- Production target: Azure Database for PostgreSQL or Cosmos DB
- Optional Redis for short-lived conversational state and rate control

### Security and operations

- Microsoft Entra ID for workforce authentication
- JWT role claims for API authorization
- Key Vault for secret storage
- Application Insights for tracing, metrics, and error monitoring
- Audit logs for every critical write and escalation event

## Key workflows

### 1. AI customer care / IVR

1. Incoming voice event arrives from ACS.
2. Speech transcription is posted to the API.
3. Conversation service looks up prior context for the customer.
4. Semantic Kernel routes the workflow and calls Azure OpenAI.
5. The system returns a response or flags human handoff.

### 2. Speech-to-speech translation

1. Voice transcript enters the orchestration service.
2. Azure OpenAI translates or normalizes intent.
3. The translated response is prepared for TTS by the voice channel.

### 3. SMS / WhatsApp continuity

1. A customer switches from voice to SMS or WhatsApp.
2. The same `customer_id` is used to retrieve prior interactions.
3. The new reply reflects the earlier voice conversation instead of restarting.

## Why Semantic Kernel matters here

Semantic Kernel is useful beyond raw prompting because it gives you a cleaner place to:

- manage reusable prompt functions
- plug in business tools and lookup actions
- keep orchestration logic outside controller code
- structure future copilots and internal support agents

## Recommended production roadmap

1. Add provider-specific adapters for ACS and WhatsApp.
2. Add queue-backed async processing for transcription and outbound delivery.
3. Move memory retrieval into a dedicated customer profile and conversation context service.
4. Add policy filters, prompt evaluation, and response QA telemetry.
5. Add tenant isolation if the platform will serve multiple business units or clients.
