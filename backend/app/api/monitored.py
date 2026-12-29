import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.monitored_company import MonitoredCompany
from app.models.run import Run
from app.schemas.runs import (
    MonitoredCompanyCreate,
    MonitoredCompanyResponse,
    MonitoredCompanyUpdate,
    RunResponse,
)
from app.services.runner import execute_research_run

router = APIRouter(prefix="/api/monitored-companies", tags=["monitored-companies"])


@router.get("", response_model=list[MonitoredCompanyResponse])
def list_monitored_companies(
    enabled_only: bool = False,
    db: Session = Depends(get_db),
) -> list[MonitoredCompanyResponse]:
    """List companies configured for monthly re-runs."""
    stmt = select(MonitoredCompany).order_by(desc(MonitoredCompany.created_at))
    if enabled_only:
        stmt = stmt.where(MonitoredCompany.monitoring_enabled.is_(True))
    companies = db.scalars(stmt).all()
    return [MonitoredCompanyResponse.model_validate(c) for c in companies]


@router.post(
    "",
    response_model=MonitoredCompanyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_monitored_company(
    payload: MonitoredCompanyCreate,
    db: Session = Depends(get_db),
) -> MonitoredCompanyResponse:
    """Add a company to monthly monitoring."""
    company = MonitoredCompany(
        company_name=payload.company_name,
        website=payload.website,
        monitoring_enabled=payload.monitoring_enabled,
        next_run_at=datetime.now(timezone.utc) + timedelta(days=30),
    )
    db.add(company)
    db.commit()
    db.refresh(company)
    return MonitoredCompanyResponse.model_validate(company)


@router.patch("/{company_id}", response_model=MonitoredCompanyResponse)
def update_monitored_company(
    company_id: uuid.UUID,
    payload: MonitoredCompanyUpdate,
    db: Session = Depends(get_db),
) -> MonitoredCompanyResponse:
    """Enable/disable monitoring or update the company website."""
    company = db.get(MonitoredCompany, company_id)
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored company not found.",
        )
    if payload.website is not None:
        company.website = payload.website
    if payload.monitoring_enabled is not None:
        company.monitoring_enabled = payload.monitoring_enabled
    db.commit()
    db.refresh(company)
    return MonitoredCompanyResponse.model_validate(company)


@router.post("/{company_id}/trigger", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
def trigger_monitored_run(
    company_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunResponse:
    """Trigger a new research run for a monitored company and schedule next check +30d."""
    company = db.get(MonitoredCompany, company_id)
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored company not found.",
        )

    now = datetime.now(timezone.utc)
    company.last_run_at = now
    company.next_run_at = now + timedelta(days=30)

    new_run = Run(
        company_name=company.company_name,
        website=company.website,
        status="pending",
    )
    db.add(new_run)
    db.commit()
    db.refresh(new_run)
    background_tasks.add_task(execute_research_run, new_run.id, skip_disambiguation=bool(new_run.website))
    return RunResponse.model_validate(new_run)
