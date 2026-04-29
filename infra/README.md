# Deployment Notes

## Recommended Azure deployment path

- Containerize the API with the provided `Dockerfile`
- Deploy to Azure Container Apps for fast operational setup
- Use Azure Key Vault for secrets
- Use Azure Database for PostgreSQL or Cosmos DB in production
- Add Azure Monitor / Application Insights for observability

## Production concerns to add next

- Entra ID integration for workforce sign-in
- Redis for throttling and transient conversation state
- Background workers for channel delivery and retries
- CI/CD with environment-based configuration promotion
