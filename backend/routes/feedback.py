"""Feedback & Product Analytics ingestion and retrieval routes."""

from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.workspace import require_workspace_access
from database import crud, models
from database.connection import get_db
from ingestion.analytics_loader import load_analytics_bytes
from ingestion.router import extract_records_from_file
from preprocessing.cleaning import preprocess_records
from preprocessing.normalization import comparison_key
from rag.retrieval import create_embeddings
from schemas.analytics_schema import AnalyticsMetricIn, AnalyticsMetricOut
from schemas.feedback_schema import FeedbackIn, FeedbackSchema, IngestionSummary

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["Feedback & Analytics"])


def _existing_customer_keys(db: Session, workspace_id: str) -> set:
    existing = crud.get_feedback(db, workspace_id=workspace_id, include_duplicates=True)
    keys = set()
    for fb in existing:
        cid = (fb.customer_id or f"anon:{fb.source}").strip().lower()
        keys.add((cid, comparison_key(fb.feedback_text)))
    return keys


@router.post("/upload", response_model=IngestionSummary)
async def upload_feedback_file(
    workspace_id: str,
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    content = await file.read()
    try:
        raw_records = extract_records_from_file(file.filename or "upload.csv", content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    cleaned, stats = preprocess_records(raw_records, existing_customer_keys=_existing_customer_keys(db, workspace_id))
    saved = crud.save_feedback_batch(db, workspace_id=workspace_id, records=cleaned)

    # Index non-duplicate records into workspace-isolated vector store
    non_dups = [
        {
            "feedback_id": fb.feedback_id,
            "workspace_id": fb.workspace_id,
            "feedback_text": fb.feedback_text,
            "source": fb.source,
            "customer_id": fb.customer_id,
        }
        for fb in saved
        if not fb.is_duplicate
    ]
    create_embeddings(workspace_id=workspace_id, feedback_records=non_dups)
    crud.log_audit(db, workspace_id, current_user.email, "feedback_uploaded", f"{file.filename}: {stats['ingested_count']} ingested")

    return IngestionSummary(
        workspace_id=workspace_id,
        filename=file.filename or "upload",
        total_rows=stats["total_rows"],
        ingested_count=stats["ingested_count"],
        duplicate_count=stats["duplicate_count"],
        invalid_count=stats["invalid_count"],
        pii_redacted_count=stats["pii_redacted_count"],
        warnings=stats["warnings"],
    )


@router.post("/feedback", response_model=FeedbackSchema, status_code=status.HTTP_201_CREATED)
def add_single_feedback(
    workspace_id: str,
    payload: FeedbackIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    cleaned, _ = preprocess_records([payload.model_dump()], existing_customer_keys=_existing_customer_keys(db, workspace_id))
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Feedback text failed validation")
    saved = crud.save_feedback_batch(db, workspace_id=workspace_id, records=cleaned)
    fb = saved[0]
    if not fb.is_duplicate:
        create_embeddings(
            workspace_id,
            [{"feedback_id": fb.feedback_id, "workspace_id": fb.workspace_id, "feedback_text": fb.feedback_text, "source": fb.source, "customer_id": fb.customer_id}],
        )
    return fb


@router.get("/feedback", response_model=List[FeedbackSchema])
def list_feedback(
    workspace_id: str,
    theme_id: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    include_duplicates: bool = Query(default=False),
    limit: Optional[int] = Query(default=None, ge=1),
    offset: int = Query(default=0, ge=0),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    rows = crud.get_feedback(db, workspace_id=workspace_id, include_duplicates=include_duplicates, limit=limit, offset=offset)
    if theme_id:
        rows = [r for r in rows if r.theme_id == theme_id]
    if sentiment:
        rows = [r for r in rows if r.sentiment == sentiment]
    return rows


@router.post("/analytics/upload", response_model=List[AnalyticsMetricOut])
async def upload_analytics_file(
    workspace_id: str,
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    content = await file.read()
    try:
        metrics = load_analytics_bytes(file.filename or "analytics.csv", content)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid analytics file: {exc}")
    saved = crud.save_analytics_metrics(db, workspace_id=workspace_id, metrics=metrics)
    crud.log_audit(db, workspace_id, current_user.email, "analytics_uploaded", f"{len(saved)} metrics")
    return saved


@router.post("/analytics", response_model=AnalyticsMetricOut, status_code=status.HTTP_201_CREATED)
def add_analytics_metric(
    workspace_id: str,
    payload: AnalyticsMetricIn,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    saved = crud.save_analytics_metrics(db, workspace_id=workspace_id, metrics=[payload.model_dump()])
    return saved[0]


@router.get("/analytics", response_model=List[AnalyticsMetricOut])
def list_analytics(
    workspace_id: str,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    return crud.get_analytics_metrics(db, workspace_id=workspace_id)
