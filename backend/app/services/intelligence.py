import logging
from threading import Lock, RLock
from sqlalchemy import delete, select
from app.ai import embeddings
from app.ai.chunking import spans, units
from app.ai.gemini import IntelligenceError
from app.models import Chunk, Document
from app.retrieval import faiss_store

logger = logging.getLogger("recallai.indexing")
_locks = [RLock() for _ in range(64)]


_active = set()
_active_guard = Lock()


def schedule(tasks, factory, cfg, doc):
    with _active_guard:
        if doc.id in _active:
            return
        _active.add(doc.id)
    tasks.add_task(_scheduled_job, factory, cfg, doc.workspace_id, doc.id)


def _scheduled_job(factory, cfg, workspace_id, identifier):
    try:
        run_job(factory, cfg, workspace_id, identifier)
    finally:
        with _active_guard:
            _active.discard(identifier)


def current_status(doc, cfg):
    with _active_guard:
        active = doc.id in _active
    if active and doc.ai_status in {"pending", "failed", "ready"}:
        return "queued"
    if not active and doc.ai_status in {"chunking", "embedding", "indexing"}:
        return "interrupted"
    if doc.ai_status == "ready" and doc.ai_profile != profile(cfg):
        return "needs_reindex"
    return doc.ai_status


def document_lock(identifier):
    return _locks[identifier.int % len(_locks)]


def profile(cfg):
    return f"v1:{cfg.embedding_model}:{cfg.embedding_dim}:{cfg.chunk_size}:{cfg.chunk_overlap}"


def selected_chunks(identifier):
    return select(Chunk).where(Chunk.document_id == identifier).order_by(Chunk.position)


def index_path(cfg, identifier):
    return cfg.index_dir / f"{identifier.hex}.faiss"


def index_for(session, cfg, doc):
    path = index_path(cfg, doc.id)
    index = faiss_store.load(path, doc.index_digest) if doc.index_digest else None
    if index is None:
        vectors = session.scalars(select(Chunk.vector).where(Chunk.document_id == doc.id).order_by(Chunk.position))
        index, doc.index_digest = faiss_store.build(path, vectors, cfg.embedding_dim)
        session.commit()
    return index


def process(session, cfg, doc):
    pages = units(doc)
    if doc.ai_profile != profile(cfg):
        doc.ai_status, doc.ai_error = "chunking", None
        session.commit()
        session.execute(delete(Chunk).where(Chunk.document_id == doc.id))
        position = 0
        for page, text in pages.items():
            for start, end in spans(text, cfg.chunk_size, cfg.chunk_overlap):
                session.add(Chunk(document_id=doc.id, page=page, position=position, start=start, end=end))
                position += 1
        if not position:
            raise IntelligenceError("No readable passages were found.", 409)
        doc.ai_profile, doc.index_digest = profile(cfg), None
    doc.ai_status, doc.ai_error = "embedding", None
    session.commit()
    while True:
        rows = list(session.scalars(selected_chunks(doc.id).where(Chunk.vector.is_(None)).limit(16)))
        if not rows:
            break
        texts = [f"title: {doc.original_filename} | text: {pages[c.page][c.start:c.end]}" for c in rows]
        session.commit()  # Return the connection to the pool during the network call.
        vectors = embeddings.embed(cfg, texts)
        for chunk, vector in zip(rows, vectors, strict=True):
            chunk.vector = vector.tobytes()
        session.commit()
    doc.ai_status = "indexing"
    session.commit()
    index_for(session, cfg, doc)
    doc.ai_status = "ready"
    session.commit()


def run_job(factory, cfg, workspace_id, identifier):
    with document_lock(identifier), factory() as session:
        doc = session.scalar(select(Document).where(Document.id == identifier, Document.workspace_id == workspace_id))
        if doc is None or doc.status != "completed":
            return
        if doc.ai_status == "ready" and doc.ai_profile == profile(cfg):
            index_for(session, cfg, doc)
            return
        try:
            process(session, cfg, doc)
        except Exception as error:
            session.rollback()
            logger.warning("Indexing failed stage=%s category=%s", doc.ai_status, type(error).__name__)
            doc.ai_error = str(error) if isinstance(error, IntelligenceError) else "Indexing failed. Retry processing."
            doc.ai_status = "failed"
            session.commit()


def source(doc, chunk, pages, score=None):
    return dict(document_id=doc.id, filename=doc.original_filename, chunk_id=chunk.id,
                chunk_index=chunk.position, page=chunk.page, excerpt=pages[chunk.page][chunk.start:chunk.end], score=score)


def retrieve(session, cfg, workspace, query, scope, task, diverse=False, project_id=None):
    statement = select(Document.id).where(Document.workspace_id == workspace)
    if project_id:
        statement = statement.where(Document.project_id == project_id)
    if scope:
        statement = statement.where(Document.id.in_(scope))
        if set(session.scalars(statement)) != set(scope):
            raise IntelligenceError("Document not found.", 404)
    available = list(session.scalars(statement.where(Document.ai_status == "ready", Document.ai_profile == profile(cfg))))
    if not available:
        return []
    session.commit()
    vector = embeddings.embed(cfg, [f"task: {task} | query: {query}"])
    hits = []
    for identifier in available:
        with document_lock(identifier):
            doc = session.get(Document, identifier, populate_existing=True)
            if doc is None or doc.ai_status != "ready" or doc.ai_profile != profile(cfg):
                continue
            index = index_for(session, cfg, doc)
            scores, positions = index.search(vector, cfg.retrieval_count)
            ranked = {int(p): float(s) for p, s in zip(positions[0], scores[0]) if p >= 0 and s >= cfg.min_similarity}
            if ranked:
                pages = units(doc)
                rows = session.scalars(selected_chunks(identifier).where(Chunk.position.in_(ranked)))
                hits.extend(source(doc, chunk, pages, ranked[chunk.position]) for chunk in rows)
    ranked_hits = sorted(hits, key=lambda item: -item["score"])
    if diverse:
        unique = {}
        for hit in ranked_hits:
            unique.setdefault((hit["document_id"], hit["excerpt"]), hit)
        ranked_hits = list(unique.values())
        leaders = {}
        for hit in ranked_hits:
            leaders.setdefault(hit["document_id"], hit)
        first = list(leaders.values())
        ranked_hits = first + [h for h in ranked_hits if h not in first]
    return ranked_hits[:cfg.retrieval_count]
