from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models import Memory, Workspace
from app.models.proactive import InsightBatch, IntelligenceControls, KnowledgeReview, LearningPath, ReviewEvent
from app.services import curriculum, topics, memory, proactive as engine, records

router = APIRouter(prefix="/intelligence", tags=["Personal intelligence"])
W = records.DEFAULT_WORKSPACE_ID
DB = Depends(get_db)


class Controls(BaseModel):
    proactive: bool = True
    recommendations: bool = True
    learning: bool = True
    personalized: bool = True
    review_days: int = Field(7, ge=1, le=90)


class Plan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    goal: str = Field(min_length=3, max_length=200)
    project_id: UUID | None = None


class PlanChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    goal: str | None = Field(None, min_length=3, max_length=200)
    started: bool | None = None
    step: int | None = Field(None, ge=0)
    done: bool | None = None
    checkpoint: str | None = Field(None, min_length=3, max_length=500)


    title: str | None = Field(None, min_length=2, max_length=160)
    reason: str | None = Field(None, min_length=2, max_length=500)
    objective: str | None = Field(None, min_length=2, max_length=500)
    practice: str | None = Field(None, min_length=2, max_length=500)
    criteria: str | None = Field(None, min_length=2, max_length=500)
    resource_links: list[HttpUrl] | None = Field(None, max_length=5)


class Review(BaseModel):
    memory_id: UUID
    outcome: Literal["understood","difficult","later","remove"]
    days: int = Field(3, ge=1, le=90)


def control(db):
    # The first dashboard can be opened by multiple tabs at once.
    if db.get_bind().dialect.name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        from sqlalchemy.dialects.postgresql import insert
    db.execute(insert(Workspace).values(id=W, name="RecallAI").on_conflict_do_nothing(index_elements=["id"]))
    db.scalar(select(Workspace).where(Workspace.id==W).with_for_update())
    row = db.get(IntelligenceControls, W)
    if row is None:
        row = IntelligenceControls(workspace_id=W)
        db.add(row)
        db.flush()
    return row


def context(db, project_id):
    if project_id and not memory.project(db, project_id):
        raise HTTPException(404, "Project unavailable.")
    settings = control(db)
    data = engine.snapshot(db, project_id, settings, memory.settings(db).retrieval_enabled)
    return settings, data


def signature(data):
    return engine.digest(["topics-v2", sorted(topics.STOP), datetime.now(timezone.utc).date().isoformat(), data])


def batch_for(db, project_id):
    return db.get(InsightBatch, (W,str(project_id or "workspace")))


def rebuild(db, project_id, manual):
    settings, data = context(db, project_id)
    if not manual and not settings.proactive:
        return
    fingerprint = signature(data)
    batch = batch_for(db, project_id)
    if batch is None:
        batch = InsightBatch(workspace_id=W, scope=str(project_id or "workspace"), hidden=[])
        db.add(batch)
    if batch.fingerprint != fingerprint:
        batch.cards = [c for c in engine.generate(*data) if c["id"] not in batch.hidden]
        batch.fingerprint = fingerprint
    db.commit()


def background_refresh(factory, project_id):
    with factory() as db:
        rebuild(db, project_id, False)


def plans(db, project_id):
    stmt = select(LearningPath).where(LearningPath.workspace_id==W, LearningPath.project_id==project_id)
    return stmt.order_by(LearningPath.updated_at.desc(), LearningPath.id)


def queue(db, project_id):
    today = datetime.now(timezone.utc).date()
    stmt = engine.active_memories(engine.scoped(select(Memory, KnowledgeReview).outerjoin(KnowledgeReview),
                         Memory, project_id)).where(
            or_(KnowledgeReview.memory_id.is_(None), (KnowledgeReview.removed.is_(False)) & (KnowledgeReview.due<=today)))
    return [dict(id=m.id, content=m.content, category=m.category, importance=m.importance,
                 last_review=r.last_review if r else None, due=r.due if r else None)
            for m,r in db.execute(stmt.order_by(Memory.pinned.desc(), Memory.importance.desc(),
                                                 Memory.created_at, Memory.id).limit(8))]


@router.get("/dashboard")
def dashboard(request: Request, tasks: BackgroundTasks, project_id: UUID | None=None, db: Session=DB):
    settings, data = context(db, project_id)
    batch = batch_for(db, project_id)
    fresh = batch is not None and batch.fingerprint == signature(data)
    cards = [c for c in batch.cards if c["id"] not in batch.hidden
             and (settings.learning or c["category"]!="gap")] if fresh else []
    status = "ready" if fresh else "refresh_required"
    if not fresh and settings.proactive:
        tasks.add_task(background_refresh, request.app.state.session_factory, project_id)
        status = "processing"
    result = dict(status=status, controls=Controls.model_validate(settings, from_attributes=True),
                  insights=cards[:8], recommendations=cards[:3] if settings.recommendations else [],
                  project_insights=[c for c in cards if c["category"]=="project"][:4],
                  gaps=[c for c in cards if c["category"]=="gap"][:3] if settings.learning else [],
                  paths=list(db.scalars(plans(db, project_id).limit(10))),
                  review=queue(db, project_id) if memory.settings(db).retrieval_enabled else [])
    db.commit()
    return result


@router.post("/refresh")
def refresh(project_id: UUID | None=None, db: Session=DB):
    rebuild(db, project_id, True)
    return {"status":"ready"}


@router.put("/settings")
def save_controls(body: Controls, db: Session=DB):
    settings = control(db)
    for key,value in body.model_dump().items():
        setattr(settings,key,value)
    db.commit()
    return body


@router.get("/insights")
def insights(project_id: UUID | None=None, category: str | None=None, offset: int=Query(0,ge=0),
             limit: int=Query(20,ge=1,le=50), db: Session=DB):
    controls, data = context(db, project_id)
    batch = batch_for(db, project_id)
    if not batch or batch.fingerprint != signature(data):
        return []
    return [c for c in batch.cards if c["id"] not in batch.hidden and
            (controls.learning or c["category"] != "gap") and
            (not category or c["category"]==category)][offset:offset+limit]


@router.delete("/insights/{identifier}",status_code=204)
def dismiss(identifier: str, project_id: UUID | None=None, db: Session=DB):
    control(db)
    batch = batch_for(db, project_id)
    if not batch or not any(c["id"]==identifier for c in batch.cards):
        raise HTTPException(404)
    batch.hidden = list(set(batch.hidden+[identifier]))
    batch.cards = [c for c in batch.cards if c["id"]!=identifier]
    db.commit()


@router.post("/learning-paths", status_code=201)
def create_path(body: Plan, db: Session=DB):
    settings,data = context(db, body.project_id)
    steps = engine.make_steps(body.goal,*data, settings.personalized)
    if not steps:
        raise HTTPException(422,"No matching source. Use a topic from a saved document or memory.")
    row = LearningPath(workspace_id=W, project_id=body.project_id, goal=body.goal, steps=steps)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/learning-paths")
def list_paths(project_id: UUID | None=None, offset: int=Query(0,ge=0), limit: int=Query(20,ge=1,le=50), db: Session=DB):
    return list(db.scalars(plans(db,project_id).offset(offset).limit(limit)))


def path(db, identifier):
    row = db.scalar(select(LearningPath).where(LearningPath.workspace_id==W,LearningPath.id==identifier).with_for_update())
    if not row:
        raise HTTPException(404)
    return row


@router.patch("/learning-paths/{identifier}")
def edit_path(identifier: UUID, body: PlanChange, db: Session=DB):
    row = path(db,identifier)
    if body.goal:
        row.goal = body.goal
    if body.started is not None:
        row.started = body.started
    changes = body.model_dump(mode="json", exclude={"step","goal","started"}, exclude_none=True)
    if body.step is None and changes:
        raise HTTPException(422, "Select the step to update.")
    if body.step is not None:
        if body.step>=len(row.steps) or not changes:
            raise HTTPException(422,"Select a valid step and completion state.")
        row.steps = [dict(s, **changes) if i==body.step else s for i,s in enumerate(row.steps)]
        if body.done is not None:
            row.started = True
    db.commit()
    db.refresh(row)
    return row


@router.delete("/learning-paths/{identifier}",status_code=204)
def delete_path(identifier: UUID, db: Session=DB):
    db.delete(path(db,identifier))
    db.commit()


@router.post("/review")
def review(body: Review, db: Session=DB):
    settings = control(db)
    item = memory.own(db,body.memory_id)
    if not item or not item.active:
        raise HTTPException(404)
    today = datetime.now(timezone.utc).date()
    row = db.get(KnowledgeReview,item.id)
    if not row:
        row = KnowledgeReview(memory_id=item.id)
        db.add(row)
    understood_days = settings.review_days
    if settings.personalized and (item.pinned or item.importance >= .8):
        understood_days = max(1, (understood_days + 1) // 2)
    interval = {"difficult":1,"later":body.days,"understood":understood_days,"remove":1}[body.outcome]
    row.due = today+timedelta(days=interval)
    row.removed = body.outcome=="remove"
    if body.outcome in {"understood","difficult"}:
        row.last_review = today
    event = ReviewEvent(memory_id=item.id, recorded_at=datetime.now(timezone.utc), outcome=body.outcome,
                        interval_days=None if row.removed else interval, next_due=None if row.removed else row.due)
    db.add(event)
    db.commit()
    return {"due":event.next_due,"removed":row.removed}


@router.get("/review-schedule")
def review_schedule(project_id: UUID | None=None, offset: int=Query(0, ge=0), limit: int=Query(30, ge=1, le=100), db: Session=DB):
    if not memory.settings(db).retrieval_enabled:
        return []
    stmt = engine.scoped(select(KnowledgeReview, Memory.content).join(Memory), Memory, project_id)
    return [dict(memory_id=r.memory_id, content=content, due=None if r.removed else r.due,
                 last_review=r.last_review, removed=r.removed)
            for r,content in db.execute(stmt.order_by(KnowledgeReview.removed, KnowledgeReview.due, Memory.id)
                                        .offset(offset).limit(limit))]


@router.get("/review-history")
def review_history(project_id: UUID | None=None, offset: int=Query(0, ge=0), limit: int=Query(30, ge=1, le=100), db: Session=DB):
    if not memory.settings(db).retrieval_enabled:
        return []
    stmt = engine.scoped(select(ReviewEvent, Memory.content, KnowledgeReview.last_review)
                         .join(Memory, Memory.id==ReviewEvent.memory_id)
                         .join(KnowledgeReview, KnowledgeReview.memory_id==Memory.id), Memory, project_id)
    return [dict(memory_id=e.memory_id, content=content, recorded_at=e.recorded_at, outcome=e.outcome,
                 interval_days=e.interval_days, next_due=e.next_due, last_review=last)
            for e,content,last in db.execute(stmt.order_by(ReviewEvent.recorded_at.desc(), ReviewEvent.id)
                                            .offset(offset).limit(limit))]


@router.get("/insights/{identifier}/comparison")
def compare_insight(identifier: str, project_id: UUID | None=None, db: Session=DB):
    _, data = context(db, project_id)
    batch = batch_for(db, project_id)
    if not batch or batch.fingerprint != signature(data):
        raise HTTPException(409, "Refresh insights to compare current source passages.")
    card = next((c for c in batch.cards if c["id"]==identifier and identifier not in batch.hidden), None)
    if not card:
        raise HTTPException(404, "Insight unavailable.")
    return {"title":card["title"], **topics.compare(card["sources"], data[1], data[0])}


@router.get("/coverage")
def coverage(domain: Literal["Reinforcement learning","Machine learning","Software architecture"],
             project_id: UUID | None=None, db: Session=DB):
    settings, data = context(db, project_id)
    return curriculum.coverage(domain, data[0]) if settings.learning else []

