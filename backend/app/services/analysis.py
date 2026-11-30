from itertools import batched
from sqlalchemy import select
from app.ai import conversation as model
from app.ai.chunking import units
from app.ai.gemini import IntelligenceError
from app.models import Document
from app.services import intelligence as ai

STYLES = {
    "quick": "Give a short overview in one paragraph.",
    "detailed": "Explain the main ideas, supporting details and qualifications.",
    "sections": "Use headings for each source section or logical topic, in reading order.",
    "takeaways": "List the most important takeaways.",
    "concepts": "Name and explain important concepts using the source definitions.",
    "actions": "Extract concrete action items. Include owners and deadlines only if given.",
    "executive": "Write an executive overview of purpose, findings, implications and decisions.",
}


def reduce_evidence(cfg, task, items):
    """Map every consecutive group, carrying original verified excerpts into each reduction."""
    while len(items) > 10:
        reduced = []
        for group in batched(items, 10):
            result = model.grounded(cfg, task + " Select at most three representative supporting quotes "
                "from this section, retaining unique facts and qualifications.", group)
            for src in result["sources"][:3]:
                reduced.append({**src, "note": result["answer"][:800]})
        items = reduced
    return items


def analyze(session, cfg, workspace, turn, history, memories=()):
    query, scope = turn.query, turn.document_ids
    if turn.mode == "general":
        text = model.completion(cfg, "Give a clearly qualified general-knowledge answer in Markdown. "
            "Treat memory as user-provided context, not verified external facts. Follow the current request first.",
            {"question": query, "history": history, "memories": list(memories)})
        return {"answer": "**General knowledge**\n\n" + text, "sources": [],
                "suggestions": ["Explain the main idea in simpler terms."]}
    if turn.mode == "question":
        expanded = model.rewrite(cfg, query, history)
        hits = ai.retrieve(session, cfg, workspace, expanded, scope, "question answering",
                           diverse=True, project_id=turn.project_id)
        session.commit()
        if not hits and memories:
            text = model.completion(cfg, "Answer from the supplied saved memories only. Label these as saved "
                "memories, acknowledge uncertain or dated information, and do not claim document citations.",
                {"question":query, "history":history, "memories":list(memories)})
            return {"answer":"**From saved memories**\n\n"+text, "sources":[], "suggestions":[]}
        return model.grounded(cfg, query, hits, [*history, *({"role":"memory","text":m["content"]} for m in memories)])

    statement = select(Document).where(Document.workspace_id == workspace)
    if turn.project_id:
        statement = statement.where(Document.project_id == turn.project_id)
    docs = list(session.scalars(statement.where(Document.id.in_(scope)) if scope else
                               statement.where(Document.ai_status == "ready")).all())
    if scope and len(docs) != len(scope):
        raise IntelligenceError("A selected document is unavailable.", 404)
    if any(ai.current_status(d, cfg) != "ready" for d in docs):
        raise IntelligenceError("Finish indexing all selected documents first.", 409)
    compare = turn.mode == "compare"
    if compare and len(docs) < 2:
        raise IntelligenceError("Select at least two indexed documents.", 422)
    task = ("Compare similarities, differences, contradictions and relationships." if compare
            else STYLES[turn.summary_type]) + " " + query
    evidence = []
    for doc in docs:
        pages = units(doc)
        chunks = [ai.source(doc, c, pages) for c in session.scalars(ai.selected_chunks(doc.id))]
        session.commit()
        candidates = reduce_evidence(cfg, task, chunks)
        if compare and len(candidates) > 1:
            brief = model.grounded(cfg, task + " Extract this document's relevant position.", candidates)
            candidates = [{**s, "note": brief["answer"][:1000]} for s in brief["sources"][:3]]
        evidence.extend(candidates)
    result = model.grounded(cfg, task, reduce_evidence(cfg, task, evidence), history)
    if compare:
        cited = {s["document_id"] for s in result["sources"]}
        missing = [d.original_filename for d in docs if d.id not in cited]
        if missing:
            result["answer"] += "\n\nInsufficient cited evidence for: " + ", ".join(missing)
    return result
