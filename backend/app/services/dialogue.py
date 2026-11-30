from datetime import datetime, timezone
import re
from fastapi.encoders import jsonable_encoder
from sqlalchemy import case, delete, select
from app.ai.gemini import IntelligenceError
from app.models import Conversation, Message
from app.services import analysis, records


def owned(session, identifier, lock=False):
    stmt = select(Conversation).where(Conversation.id == identifier,
                                      Conversation.workspace_id == records.DEFAULT_WORKSPACE_ID)
    chat = session.scalar(stmt.with_for_update() if lock else stmt)
    if chat is None:
        raise IntelligenceError("Conversation not found.", 404)
    return chat


def recent(session, identifier, limit=64):
    return list(session.scalars(select(Message).where(Message.conversation_id == identifier)
                .order_by(Message.created_at.desc(),
                          case((Message.role == "assistant", 1), else_=0).desc(),
                          Message.id.desc()).limit(limit)))


def scope_key(turn):
    return {"documents": sorted(map(str, turn.document_ids or [])), "general": turn.mode == "general",
            "project": str(turn.project_id) if turn.project_id else None}


def history_for(rows, turn):
    scope = scope_key(turn)
    compatible = [m for m in rows if (m.response_metadata or {}).get("scope") in
                  (scope, {key:value for key,value in scope.items() if key != "project"} if scope["project"] is None else scope)]
    words = set(re.findall(r"\w{3,}", turn.query.casefold()))
    older = [(len(words.intersection(re.findall(r"\w{3,}", m.content.casefold()))), i, m)
             for i, m in enumerate(compatible[6:])]
    older.sort(key=lambda item: (-item[0], item[1]))
    selected = {m.id for score, _, m in older[:2] if score}
    selected.update(m.id for m in compatible[:6])
    return [{"role": m.role, "text": m.content[:1600]} for m in reversed(compatible) if m.id in selected]


def check_head(rows, expected):
    if (rows[0].id if rows else None) != expected:
        raise IntelligenceError("Conversation changed. Reopen it before sending another turn.", 409)


def recall(session, cfg, workspace, turn, semantic=True):
    from app.services import memory
    from app.models.proactive import IntelligenceControls
    from app.models import MemorySettings
    privacy = session.get(MemorySettings, workspace)
    if (privacy and not privacy.retrieval_enabled) or turn.mode not in {"question","general"}:
        return []
    settings = session.get(IntelligenceControls, workspace)
    options = dict(limit=3, semantic=semantic, document_ids=turn.document_ids, query_vectors={})
    project = memory.ranked(session, cfg, turn.query, turn.project_id, **options) if turn.project_id else []
    general = memory.ranked(session, cfg, turn.query, include_project=False, **options)
    return [(score,row) for score,row in [*project,*general]
            if row.category != "preference" or settings is None or settings.personalized][:3]


def save_turn(session, cfg, identifier, turn):
    chat = owned(session, identifier)
    if chat.project_id != turn.project_id:
        raise IntelligenceError("This conversation belongs to another project context.", 409)
    existing = records.message(session, identifier, turn.request_id)
    if existing and existing.role == "assistant":
        return existing
    rows = recent(session, identifier)
    check_head(rows, turn.after)
    if turn.regenerate:
        if len(rows) < 2 or rows[0].role != "assistant" or rows[1].role != "user":
            raise IntelligenceError("Only the latest answer can be regenerated.", 409)
        original = (rows[1].response_metadata or {}).get("input")
        if original != turn.model_dump(mode="json", exclude={"request_id", "after", "regenerate"}):
            raise IntelligenceError("Regeneration requires the original question and sources.", 409)
    history = history_for(rows[2:] if turn.regenerate else rows, turn)
    workspace = chat.workspace_id
    session.commit()
    recalled = [dict(id=str(row.id), content=row.content, source=row.source_type)
                for _, row in recall(session, cfg, workspace, turn)]
    result = analysis.analyze(session, cfg, workspace, turn, history, recalled)
    session.commit()
    chat = owned(session, identifier, lock=True)
    existing = records.message(session, identifier, turn.request_id)
    if existing and existing.role == "assistant":
        return existing
    latest = recent(session, identifier, 1)
    check_head(latest, turn.after)
    scope = scope_key(turn)
    if turn.regenerate:
        session.delete(latest[0])
    else:
        user = records.create_message(session, identifier, "user", turn.query)
        user.response_metadata = {"scope": scope, "input": turn.model_dump(mode="json",
            exclude={"request_id", "after", "regenerate"})}
        session.flush()
        if not latest and chat.title == "New conversation":
            chat.title = turn.query[:88]
    answer = Message(id=turn.request_id, conversation_id=identifier, role="assistant", content=result["answer"],
                     response_metadata=jsonable_encoder({"scope": scope, "sources": result["sources"],
                                                         "suggestions": result["suggestions"],
                                                         "memories": recalled}))
    session.add(answer)
    chat.updated_at = datetime.now(timezone.utc)
    session.commit()
    return answer


def clear(session, identifier):
    chat = owned(session, identifier, lock=True)
    session.execute(delete(Message).where(Message.conversation_id == identifier))
    chat.updated_at = datetime.now(timezone.utc)
    session.commit()
