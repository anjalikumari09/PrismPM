"""PM agent routes. A run is saved after every step, so it can be paused, approved or stopped."""

import time
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from agents.agent_tools import ToolContext, ToolError, call
from agents.pm_agent import MAX_STEPS
from backend.auth import get_current_user
from backend.workspace import require_workspace_access
from database import crud, models
from database.connection import get_db
from orchestration.agent_graph import build_agent_graph, make_step
from preprocessing.pii_redaction import redact_pii
from schemas.agent_schema import AgentDecisionIn, AgentRunIn, AgentRunOut

router = APIRouter(prefix="/workspaces/{workspace_id}/agent/runs", tags=["PM Agent"])
Run = models.AgentRun
STUCK_AFTER = timedelta(minutes=5)


def _find(db: Session, workspace_id: str, run_id: str) -> models.AgentRun:
    run = db.query(Run).filter(Run.workspace_id == workspace_id, Run.run_id == run_id).first()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found")
    return run


def _claim(db: Session, run: models.AgentRun, expected: str) -> None:
    """Take the run in one database step, so a double click can't do the same work twice."""
    abandoned = and_(Run.status == "working", Run.resume_status == expected, Run.updated_at < datetime.utcnow() - STUCK_AFTER)
    taken = db.query(Run).filter(Run.run_id == run.run_id, or_(Run.status == expected, abandoned)).update(
        {"status": "working", "resume_status": expected, "updated_at": datetime.utcnow()}, synchronize_session=False
    )
    db.commit()
    db.refresh(run)
    if not taken:
        words = {"awaiting_approval": "The agent is waiting for your approval.", "working": "The agent is already working on this step."}
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=words.get(run.status, f"This run is {run.status.replace('_', ' ')}."))


def _save(db: Session, run: models.AgentRun, **changes) -> models.AgentRun:
    """Save the outcome, unless the PM pressed Stop in the meantime."""
    db.refresh(run)
    for key, value in changes.items():
        if not (run.status == "stopped" and key in ("status", "pending")):
            setattr(run, key, value)
    run.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


@router.post("", response_model=AgentRunOut, status_code=status.HTTP_201_CREATED)
def start_run(workspace_id: str, payload: AgentRunIn, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_workspace_access(db, workspace_id, current_user)
    goal = redact_pii(payload.goal.strip())[0]
    if len(goal) < 3:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Write a goal for the agent.")
    run = Run(workspace_id=workspace_id, created_by=current_user.email, goal=goal)
    db.add(run)
    db.commit()
    db.refresh(run)
    crud.log_audit(db, workspace_id, current_user.email, "agent_started", goal)
    return run


@router.get("", response_model=List[AgentRunOut])
def list_runs(workspace_id: str, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_workspace_access(db, workspace_id, current_user)
    return db.query(Run).filter(Run.workspace_id == workspace_id).order_by(Run.created_at.desc()).limit(20).all()


@router.get("/{run_id}", response_model=AgentRunOut)
def get_run(workspace_id: str, run_id: str, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_workspace_access(db, workspace_id, current_user)
    return _find(db, workspace_id, run_id)


@router.post("/{run_id}/step", response_model=AgentRunOut)
def take_step(
    workspace_id: str,
    run_id: str,
    turns: int = Query(default=1, ge=1, le=MAX_STEPS + 1),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Let the agent think and act. One turn at a time keeps the page live; more turns run in one call."""
    require_workspace_access(db, workspace_id, current_user)
    run = _find(db, workspace_id, run_id)
    _claim(db, run, "running")
    before = {"goal": run.goal, "steps": run.steps or [], "pending": None, "answer": None, "warnings": [], "status": "running", "turns": turns}
    try:
        after = build_agent_graph(ToolContext(db, workspace_id, current_user)).invoke(before, {"recursion_limit": 50})
    except Exception:
        db.rollback()
        _save(db, run, status="running")  # the PM can try the step again
        raise
    return _save(db, run, **{k: after.get(k) for k in ("steps", "pending", "answer", "warnings", "status")})


@router.post("/{run_id}/decision", response_model=AgentRunOut)
def decide(workspace_id: str, run_id: str, payload: AgentDecisionIn, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Approve or decline the one action the agent is waiting for."""
    require_workspace_access(db, workspace_id, current_user)
    run = _find(db, workspace_id, run_id)
    _claim(db, run, "awaiting_approval")
    move, steps, started = dict(run.pending or {}), list(run.steps or []), time.perf_counter()
    if payload.approved:
        try:
            result, ok = call(ToolContext(db, workspace_id, current_user), move["tool"], move.get("args", {})), True
        except ToolError as exc:
            result, ok = str(exc), False
        except Exception:
            db.rollback()
            _save(db, run, status="awaiting_approval")
            raise
    else:
        note = redact_pii((payload.note or "").strip())[0]
        move["by"] = "pm"
        result, ok = "The PM declined this step." + (f" Reason: {note}" if note else ""), False
    crud.log_audit(db, workspace_id, current_user.email, "agent_approved" if payload.approved else "agent_declined", f"{move['tool']}: {result[:200]}")
    return _save(db, run, steps=[*steps, make_step(steps, move, result, ok, started)], pending=None, status="running")


@router.post("/{run_id}/stop", response_model=AgentRunOut)
def stop_run(workspace_id: str, run_id: str, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_workspace_access(db, workspace_id, current_user)
    run = _find(db, workspace_id, run_id)
    if run.status not in ("done", "stopped"):
        run.status, run.pending, run.updated_at = "stopped", None, datetime.utcnow()
        db.commit()
        db.refresh(run)
        crud.log_audit(db, workspace_id, current_user.email, "agent_stopped", run.goal)
    return run
