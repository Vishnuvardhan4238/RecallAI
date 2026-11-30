# RecallAI memory and knowledge search

Open `/memory` to create projects and memories, edit or pin memories, review their sources, and control automatic extraction. Extraction from documents and conversations is off by default. Retrieval into AI answers is on by default. The backend remains a single local workspace without authentication; keep it bound to localhost.

## Knowledge graph and fact review

Graph view opens in Focus mode. Search or browse to select a starting node and inspect its recorded relationships. The Explorer requests `/api/v1/memories/graph?complete=true` when you start exploring. The default API response retains its limits of 100 memories and 200 explicit links for existing callers. Project, document and conversation associations appear as edges. The History button shows previous memory text and conflict resolutions. See the [Explorer guide](PROACTIVE.md#using-the-knowledge-explorer) for navigation and full-graph controls.

For contradiction review, enter Subject, Relation and Value when saving a structured fact. A second active fact with the same subject and relation, in the same project, but a different value is flagged. Both claims remain until you classify the older one as changed information, an earlier error, or a different context. Different contexts require a written explanation and retain both active facts with a relationship. Sources and revision records are retained. Unstructured prose is not automatically asserted to be contradictory; ambiguous claims need human review.

## Projects, chat and search

Create a project in Memory, assign documents to it from My Documents, and choose that project in AI Chat. New conversations retain the selected project. Project chat searches that project's documents and memories, while general memories can still provide relevant context. Switching to General workspace removes the project filter. Conversation scope is saved in PostgreSQL.

The Search page queries memories, indexed document passages, document text keyword matches, conversation messages and titles, and projects. Results identify their source and link to the corresponding record. PDF passage links include a page fragment when a page is known. Semantic document search uses the existing Gemini and FAISS pipeline when available; keyword document search works without it. Search is capped at 50 results. The API routes include `POST /api/v1/knowledge/search`, `PATCH /api/v1/documents/{id}/project`, `GET /api/v1/memory-conflicts`, `POST /api/v1/memory-conflicts/resolve`, and `GET /api/v1/memories/{id}/history`. Swagger lists all contracts.

## Storage, setup and checks

Migration `0004_memory` adds projects, memories, sources, relationships and workspace controls. Additive migration `0005_memory_completion` adds document and conversation project associations plus `memory_revisions`. Existing documents and conversations are preserved with a null project. The configured Neon database reported `0005_memory_completion (head)` on 28 November 2026.

From `C:\Users\eagle\Downloads\RecallAI\backend`, run `.\.venv\Scripts\python.exe -m alembic current` to inspect the applied revision. Restart the backend with `.\.venv\Scripts\python.exe -m app`. From `C:\Users\eagle\Downloads\RecallAI\frontend`, run `npm.cmd run dev`. For offline checks, run `.\.venv\Scripts\python.exe -m pytest -q` from `backend`, then `npm.cmd run build` from `frontend`. The optional live provider tests use synthetic data and temporary SQLite: set `RECALLAI_LIVE_GEMINI=1` only in a local terminal and run `.\.venv\Scripts\python.exe -m pytest -q tests\test_live_memory.py` from `backend`.

Automatic extraction requires Gemini quota and may fail transiently when the provider is unavailable. The extraction endpoints require exact source quotes before a memory is saved. Memory ranking combines lexical relevance, embedding similarity when available, importance and pinning. Exact normalized duplicates merge; similar claims need review. Local storage and FAISS indexes still need durable hosting before deployment.
