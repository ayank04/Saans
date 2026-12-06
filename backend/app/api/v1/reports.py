import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2.elements import WKTElement
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.schema import PollutionReport
from app.services.geo_utils import extract_coordinates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reports", tags=["reports"])

ALLOWED_CATEGORIES = {
    "Garbage Burning",
    "Construction Dust",
    "Heavy Vehicle Smoke",
    "Industrial Fugitive",
    "Other",
}


class PollutionReportCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=5, max_length=1500)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    location_label: Optional[str] = Field(None, max_length=150)

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        cleaned = v.strip()
        if cleaned not in ALLOWED_CATEGORIES:
            raise ValueError(
                f"Invalid category '{cleaned}'. Allowed categories: {', '.join(sorted(ALLOWED_CATEGORIES))}"
            )
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Description must be at least 5 characters.")
        return cleaned


class PollutionReportResponse(BaseModel):
    id: int
    report_timestamp: datetime
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    category: str
    description: str
    status: str
    image_path: Optional[str] = None
    predicted_class: Optional[str] = None
    confidence: Optional[float] = None
    data_classification: str = "user-submitted"
    measurement_semantics: str = "user_submitted"
    is_verified: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PollutionReportListResponse(BaseModel):
    total: int
    reports: List[PollutionReportResponse]
    data_classification: str = "user-submitted"
    photo_upload_supported: bool = False
    verification_note: str = (
        "Reports are community-submitted observations stored in PostGIS. "
        "Status 'pending' indicates unverified citizen reports awaiting municipal or sensor cross-check."
    )


def _to_response(report: PollutionReport) -> PollutionReportResponse:
    lon, lat = extract_coordinates(report.location)
    ts = report.report_timestamp
    if ts and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    ca = report.created_at
    if ca and ca.tzinfo is None:
        ca = ca.replace(tzinfo=timezone.utc)

    return PollutionReportResponse(
        id=report.id,
        report_timestamp=ts,
        latitude=lat,
        longitude=lon,
        category=report.category,
        description=report.description or "",
        status=report.status,
        image_path=report.image_path,
        predicted_class=report.predicted_class,
        confidence=report.confidence,
        data_classification="user-submitted",
        is_verified=report.status.lower() == "verified",
        created_at=ca,
    )


@router.get("", response_model=PollutionReportListResponse)
def list_reports(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieve persisted citizen pollution reports from PostGIS."""
    try:
        query = db.query(PollutionReport)
        if category and category.lower() != "all":
            query = query.filter(PollutionReport.category == category)

        total = query.count()
        rows = (
            query.order_by(PollutionReport.report_timestamp.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return PollutionReportListResponse(
            total=total,
            reports=[_to_response(r) for r in rows],
        )
    except OperationalError as e:
        logger.error(f"Database operational error in list_reports: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )
    except SQLAlchemyError as e:
        logger.error(f"Database error in list_reports: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch citizen reports.",
        )


@router.post("", response_model=PollutionReportResponse, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: PollutionReportCreate,
    db: Session = Depends(get_db),
):
    """Persist a new citizen pollution incident report in the pollution_reports PostGIS table."""
    try:
        now = datetime.now(timezone.utc)
        desc = payload.description
        if payload.location_label:
            label = payload.location_label.strip()
            if label and label.lower() not in desc.lower():
                desc = f"[{label}] {desc}"

        loc_wkt = f"POINT({payload.longitude} {payload.latitude})"
        report = PollutionReport(
            report_timestamp=now,
            location=WKTElement(loc_wkt, srid=4326),
            category=payload.category,
            description=desc,
            image_path=None,
            predicted_class=None,
            confidence=None,
            status="pending",
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return _to_response(report)
    except OperationalError as e:
        db.rollback()
        logger.error(f"Database operational error in create_report: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable.",
        )
    except SQLAlchemyError as e:
        db.rollback()
        logger.error(f"Database error in create_report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist citizen report.",
        )
