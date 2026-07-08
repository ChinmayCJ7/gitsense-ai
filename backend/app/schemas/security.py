from datetime import datetime
from pydantic import BaseModel, ConfigDict


class SecurityReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repository_id: str
    risk_level: str
    secrets_found: int
    vulnerable_dependencies: int
    findings_json: list[dict] | None
    scanned_at: datetime


class SecuritySummaryOut(BaseModel):
    total_scanned_repositories: int
    critical_risk_repositories: int
    high_risk_repositories: int
    medium_risk_repositories: int
    low_risk_repositories: int
    total_secrets_found: int
    total_vulnerable_dependencies: int
