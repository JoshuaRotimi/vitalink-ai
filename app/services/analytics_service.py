from app.models.schemas import DashboardSummary
from app.repositories.postgres_repository import PostgresRepository


class AnalyticsService:
    def __init__(self, repository: PostgresRepository) -> None:
        self.repository = repository

    def dashboard_summary(self) -> DashboardSummary:
        return self.repository.dashboard_summary()
