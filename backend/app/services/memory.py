import re
from datetime import datetime, timezone
from uuid import UUID
import numpy as np
from sqlalchemy import func, or_, select
from app.ai import embeddings
from app.models.memory import Memory, MemoryLink, MemorySettings, MemorySource, MemoryRevision, Project
from app.services.records import DEFAULT_WORKSPACE_ID

def settings(session):
    row = session.get(MemorySettings, DEFAULT_WORKSPACE_ID)
    if row is None:
        row = MemorySettings(workspace_id=DEFAULT_WORKSPACE_ID)
        session.add(row)
        session.flush()
    return row

def own(session, identifier):
    return session.scalar(select(Memory).where(Memory.id == identifier, Memory.workspace_id == DEFAULT_WORKSPACE_ID))

def project(session, identifier):
    return session.scalar(select(Project).where(Project.id == identifier, Project.workspace_id == DEFAULT_WORKSPACE_ID))

def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))

def validate_source(session, kind, identifier):
    if identifier is None:
        return
    from app.models import Document, Conversation
    model = {"document": Document, "conversation": Conversation}.get(kind)
    if model is None or session.scalar(select(model.id).where(model.id == identifier,
                            model.workspace_id == DEFAULT_WORKSPACE_ID)) is None:
        raise ValueError("Source is unavailable.")

def create(session, cfg, data):
    if data.project_id and not project(session, data.project_id):
        raise ValueError("Project is unavailable.")
    validate_source(session, data.source_type, data.source_id)
    if data.source_type == "document" and data.evidence:
        from app.models import Document
        document = session.get(Document, data.source_id)
        if data.evidence not in (document.extracted_text or ""):
            raise ValueError("Evidence does not appear in the source document.")
    existing = list(session.scalars(select(Memory).where(Memory.workspace_id == DEFAULT_WORKSPACE_ID,
        Memory.project_id == data.project_id, Memory.category == data.category, Memory.active.is_(True))))
    match = next((item for item in existing if normalize(item.content) == normalize(data.content)), None)
    if match:
        if data.source_id and not session.scalar(select(MemorySource).where(MemorySource.memory_id == match.id,
                MemorySource.source_type == data.source_type, MemorySource.source_id == data.source_id)):
            session.add(MemorySource(memory_id=match.id, source_type=data.source_type,
                                    source_id=data.source_id, excerpt=data.evidence))
        match.importance = max(match.importance, data.importance)
        return match
    if data.subject and data.predicate and data.object:
        conflicts = list(session.scalars(select(Memory).where(
            Memory.workspace_id == DEFAULT_WORKSPACE_ID, Memory.project_id == data.project_id,
            func.lower(Memory.subject) == data.subject.casefold(),
            func.lower(Memory.predicate) == data.predicate.casefold(),
            Memory.active.is_(True))))
        for older in conflicts:
            if normalize(older.object or "") != normalize(data.object):
                # Keep both claims until a person resolves whether this was a change or a conflict.
                older.confidence = min(older.confidence, .6)
    row = Memory(workspace_id=DEFAULT_WORKSPACE_ID, **data.model_dump(exclude={"source_id", "source_type", "evidence"}),
                 source_type=data.source_type, source_id=data.source_id, evidence=data.evidence)
    session.add(row)
    session.flush()
    if data.source_id:
        session.add(MemorySource(memory_id=row.id, source_type=data.source_type,
                                source_id=data.source_id, excerpt=data.evidence))
    if cfg.gemini_api_key:
        session.flush()
        session.commit()
        try:
            row.embedding = embeddings.embed(cfg, [row.content])[0].astype("<f4").tobytes()
            row.embedding_profile = cfg.embedding_model + ":" + str(cfg.embedding_dim)
        except Exception:
            session.rollback()
            row = session.get(Memory, row.id)
    return row

def ranked(session, cfg, query, project_id=None, category=None, limit=10, semantic=True,
           include_project=True, document_ids=None, query_vectors=None):
    stmt = select(Memory).where(Memory.workspace_id == DEFAULT_WORKSPACE_ID, Memory.active.is_(True))
    if project_id: stmt = stmt.where(Memory.project_id == project_id)
    elif not include_project: stmt = stmt.where(Memory.project_id.is_(None))
    if category: stmt = stmt.where(Memory.category == category)
    if document_ids:
        matching_sources = select(MemorySource.memory_id).where(MemorySource.source_type=="document",
                                                                MemorySource.source_id.in_(document_ids))
        stmt = stmt.where(or_(Memory.source_type!="document", Memory.source_id.in_(document_ids),
                              Memory.id.in_(matching_sources)))
    if semantic and cfg.gemini_api_key:
        from sqlalchemy.orm import undefer
        stmt = stmt.options(undefer(Memory.embedding))
    rows = list(session.scalars(stmt.order_by(Memory.pinned.desc(), Memory.updated_at.desc(), Memory.id).limit(500)))
    # Functional words should never make an unrelated memory eligible.
    stop = {"a","an","and","are","as","at","be","by","did","do","does","for","from","how","i","in",
            "is","it","me","my","of","on","or","our","that","the","their","this","to","was","what",
            "when","which","with","would","you","your"}
    tokens = set(normalize(query).split()) - stop
    vector = None
    if semantic and cfg.gemini_api_key and any(r.embedding for r in rows):
        cache = query_vectors if query_vectors is not None else {}
        if query not in cache:
            try:
                cache[query] = embeddings.embed(cfg, [query])[0]
            except Exception:
                cache[query] = None
        vector = cache[query]
    now = datetime.now(timezone.utc)
    scored = []
    for row in rows:
        if row.expires_at and row.expires_at.replace(tzinfo=timezone.utc) < now: continue
        lexical = len(tokens & set(normalize(row.content).split())) / max(1, len(tokens))
        similarity = 0.0
        if vector is not None and row.embedding_profile == cfg.embedding_model + ":" + str(cfg.embedding_dim):
            stored = np.frombuffer(row.embedding, dtype="<f4")
            if stored.shape == vector.shape: similarity = max(0, float(np.dot(stored, vector)))
        score = .55 * similarity + .25 * lexical + .12 * row.importance + .05 * int(row.pinned) + .03 * min(row.used_count, 10) / 10
        if project_id and row.project_id == project_id: score += .12
        if not query or lexical > 0 or similarity >= .35: scored.append((score, row))
    return sorted(scored, key=lambda pair: -pair[0])[:limit]
