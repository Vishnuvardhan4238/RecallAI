# RecallAI development progress

## Prompt 1 · Blueprint

Complete. The [master blueprint](MASTER_BLUEPRINT.md) defines the stack, interface contracts, architecture and acceptance criteria for Prompts 2–9.

## Prompt 2 · Project foundation

**Date:** 27 November 2026  
**Status:** Implemented and verified on Windows.

### Delivered

- [x] React/TypeScript/Vite shell with a responsive sidebar, Dashboard, document/AI/search/study availability routes, and an unknown-route screen.
- [x] Tailwind design tokens, Motion for React, locally served fonts, Lucide icons and keyboard navigation.
- [x] Centralized frontend URL and Fetch client with real liveness, timeout, error and retry handling.
- [x] FastAPI app factory, liveness, development Swagger/OpenAPI, strict origin allowlist, structured errors, and request IDs with safe logs.
- [x] Windows setup, environment templates, npm and Python lockfiles, dependency scopes, ignored local files and the stage verifier.

### Observed checks

| Check | Environment and result |
|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 2` (root) | Windows x64, Python 3.12.10, Node 22.17.0, npm 10.9.2. Python dependency check, five backend tests, TypeScript and Vite production build passed. |
| TestClient contract | Startup, liveness body and headers, local CORS and blocked origin, error envelopes for 404/422/500, and production HTTPS origin validation passed. |
| Chrome desktop at 1440 px | Dashboard, disabled upload, empty library, sidebar destinations, quick action, direct-route reload and unknown-route screen passed. |
| Chrome mobile at 375 px with reduced motion | No horizontal overflow. Navigation opened and closed via Escape, returned keyboard focus, and closed on route selection. |
| API in Chrome | The real UI moved from unavailable to connected after the API started and Retry was clicked. Swagger rendered the liveness operation. The health endpoint returned `{"status":"ok","application":"RecallAI","version":"0.1.0"}`. |
| Development settings | Verified the browser and servers together on the standard 5173/8000 ports and on isolated loopback ports with an overridden base URL, API port and CORS origin. Both runs used credential-free settings. |

### Decisions and next stage

- The setup uses 64-bit Python 3.12 and Node 22/24. Python 3.12 and Node 22 were exercised here. The baseline API launcher uses one Uvicorn process. Optional hot reload uses an additional Windows process and encountered a sandbox restriction during verification.
- The FAISS package registry lists compatible Windows x64 and Linux x64 wheels for Python 3.12. The native install/import check moves to Prompt 5 to respect Prompt 2's dependency and implementation scope. [FAISS CPU release files](https://pypi.org/project/faiss-cpu/#files)
- Prompt 3 starts database and backend core work. The owner creates isolated Neon development and test databases and enters credentials privately during that stage.

## Prompt 3 · Database and backend core

**Date:** 27 November 2026

**Implemented:** PostgreSQL settings, SQLAlchemy engine and sessions, four registered tables, the initial Alembic migration, document metadata services, conversation and message routes, and database readiness. Existing liveness and dashboard routes remain in place.

**Automated verification:** `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 3` passed. Ten backend tests passed using temporary SQLite databases, including migration comparison against ORM metadata, metadata CRUD, saved conversations, message ordering and cascade deletion, invalid inputs, health routes, and the existing Prompt 2 API behavior. `pip check`, TypeScript and the Vite production build passed. An earlier test exposed an SQLite cascade problem, which was fixed and retested.

**Manual Neon verification pending:** The owner must create a Neon project, put pooled and direct URLs in the ignored backend `.env`, apply `0001_core`, and check `/api/v1/health/ready`. [Beginner setup](DATABASE_SETUP.md)

**Architecture decision:** This prompt explicitly defers authentication. The prior blueprint placed operator access in Prompt 3. The new CRUD routes are for local development with the API bound to `127.0.0.1`. Before exposing a backend publicly, add the workspace access boundary. The singleton workspace ID and foreign keys preserve the ownership path.

**Next stage:** Prompt 4 adds actual document upload and processing after the Neon migration and readiness check.

## Prompt 4 · Document upload and processing

**Date:** 28 November 2026

**Implemented:** Local private file storage, PDF/DOCX/TXT validation and text extraction, additive extracted-content fields, upload and content routes, processing status, a responsive document library with progress and deletion, and updated setup instructions.

**Database:** Applied additive migration `0002_document_content` to the configured Neon database. `alembic current` reported `0002_document_content (head)`. Read-only API checks returned 200 for readiness and document listing; OpenAPI includes the upload route.

**Tests:** The final Stage 4 verifier passed: dependency check, 13 isolated backend tests (including existing Prompt 2–3 checks and TXT/PDF/DOCX upload cases), frontend TypeScript check and Vite production build. The rebuild after correcting the CSS warning completed without warnings.

**Limits:** Processing happens during the upload request and accepts one file at a time. Local storage needs a persistent disk for any later hosted deployment. OCR for image-only PDFs belongs to a later stage. The backend remains local until access control is added. The frontend's 10 MiB validation matches the default backend limit; changing the backend limit also requires updating the frontend limit.

**Blueprint amendment:** The explicit Prompt 4 scope calls for local private file storage and extraction, without chunking, durable jobs or retry processing. The original blueprint proposed database-stored originals and those further ingestion steps in Prompt 4. This implementation follows the later user instruction. Migration `0002_document_content` adds extracted text and page metadata; it does not move or rewrite any existing document bytes. A future hosted deployment will need persistent private storage or a cloud storage adapter, and later stages must schedule chunking and durable processing before production release.

**Next stage:** Prompt 5 adds Gemini, embeddings, FAISS retrieval and grounded answers.

### Upload route incident · 28 November 2026

The owner observed HTTP 405 and a Swagger schema without upload. The disk implementation already included `POST /api/v1/documents/upload`, but an older `python -m app` process was occupying port 8000. That process was stopped and the current backend was started from `backend/.venv`. The live OpenAPI schema then listed the POST under Documents with `multipart/form-data`; liveness returned 200 and an unsupported-file POST reached the route and returned 415. No Neon data was changed. A regression test now checks the Swagger operation and multipart contract. The isolated backend suite passed 14 tests.

## Prompt 5 · Document intelligence

Implemented chunk spans, resumable embedding batches, private FAISS caches, scoped semantic retrieval, cited answers, and library/search/chat interfaces. Applied additive migration `0003_intelligence` and verified Neon readiness and all five new routes on the running API. The Stage 5 verifier passed dependency validation, 18 backend tests, TypeScript and Vite production build. Headless Chrome submitted scoped searches and questions and displayed citations at a 375 px viewport using fixture responses. The live document list returned 200. Gemini was mocked for verification. The live provider checkpoint subsequently passed. [Configuration and limitations](INTELLIGENCE.md). Prompt 6 builds on these routes for conversations, summaries and comparisons.

## Prompt 5 live checkpoint and Prompt 6 acceptance

Using two synthetic documents and temporary SQLite, verified real embeddings, FAISS retrieval, standalone grounded QA and a citation for the correct second-coil material (silver). The existing Neon database passed readiness and remains at 0003_intelligence (head).

The new conversation flow persists messages, supports scoped follow-ups, seven summary styles, comparisons and source inspection. A live provider call exposed a nested response schema that exceeded Gemini's grammar limit. After simplifying the transmitted schema, the opt-in live test passed cited questions, a referential follow-up, a summary and a comparison citing both documents. Local citation and structured response validation remain in place.

Final Windows verification passed dependency validation, 29 offline tests, TypeScript and the Vite production build. The billable test was skipped in the offline suite and passed separately. Chrome passed the fixture-backed chat workflow at mobile and desktop widths. The restarted API and frontend both returned HTTP 200. See [conversation setup and file inventory](CONVERSATIONS.md). Next planned stage is Prompt 7 study tools.

## Prompt 7 · Personal knowledge memory

Implemented additive memory and project tables, workspace settings, explicit memory CRUD, exact duplicate merging, bounded hybrid memory ranking, memory retrieval in questions and general knowledge answers, manual and opt-in automatic extraction, source records, relationships, commands and a Memory page. Neon reports `0004_memory (head)`. The isolated suite passed 31 tests with one opt-in live Gemini test skipped. TypeScript and the production build passed. A Prompt 6 follow-up ordering bug found during regression was corrected. See [memory implementation and current limits](MEMORY.md). The Memory page and new Gemini extraction route still need interactive browser and live provider verification. Automatic extraction, contradiction resolution and a full graph interaction remain open.

### Prompt 7 completion pass · 28 November 2026

Added actual graph edges and node/relationship inspection, structured fact conflict review and revision history, project associations for documents and conversations, project-aware chat, and unified knowledge search. Migration `0005_memory_completion` was applied without resetting data; `alembic current` reported `0005_memory_completion (head)`. The graph is capped at 100 memories and 200 explicit relationships. Structured facts that conflict in the same project remain visible for review. Unstructured or different-context claims still require human judgment.

The isolated backend suite passed **36 tests**; three opt-in live tests were skipped in that offline run. This includes opt-in automatic extraction after upload with a mocked provider. TypeScript and the Vite production build passed. Fixture-backed Chrome checks passed for Memory Center create/edit/delete, filters, history, conflict review, graph relationships, search source navigation, project chat, and responsive widths; the existing chat browser test passed. A read-only Chrome smoke check against the local API passed for Memory, Graph, Search and Chat. Separately, both live Gemini memory extraction and project-memory question answering passed with synthetic temporary SQLite data. A transient Gemini ServerError occurred on one earlier live chat attempt and resolved on the next attempt. The live UI with personal Neon records was not used for destructive browser checks. See [memory setup and limitations](MEMORY.md).

### Final verification pass · 28 November 2026

Graph paging and neighbor expansion now keep larger graphs visible. Project scoped knowledge search now validates source types and includes conversations found by title. Case variations in structured fact subjects and relations resolve as the same conflict. The offline backend suite passed 36 tests with three opt-in live tests skipped, and frontend TypeScript and production build passed. Chrome verified paging, expansion, pan, relationship inspection, memory CRUD, conflict review and search navigation with isolated fixtures. The existing chat Chrome regression and a read-only Chrome check against the Neon-backed API passed. Neon reported `0005_memory_completion (head)` and API readiness returned 200.

The live Gemini checks had passed earlier using synthetic temporary SQLite data, including a project memory answer, a context-aware follow-up and explicit memory extraction. On this final attempt, the provider returned a server error for answering and HTTP 429 for extraction. No Neon records were changed by the live tests. The API now describes provider 5xx responses as temporary unavailability; retry the optional live tests after quota recovers. Automatic extraction remains opt-in and was verified with a mocked provider in the offline suite. Large graph datasets are bounded, and contradiction detection applies to structured facts with a shared subject and relation.

## Prompt 8 · Proactive intelligence — 29 November 2026

**Release status: Complete with minor limitations.** The Intelligence dashboard uses existing workspace and project sources for dated insights, recommendations, potential coverage gaps, saved learning paths, scheduled reviews and graph exploration. Source changes invalidate cached suggestions. Automatic refresh, recommendations, learning suggestions and personalization have separate controls. See the [Intelligence guide](PROACTIVE.md) for scope, storage, endpoints and Windows commands.

The Stage 8 release verifier passed dependency checks, 39 isolated backend tests, TypeScript, Vite production build and Chrome acceptance on the built frontend with a disposable FastAPI/SQLite backend. Three opt-in Gemini tests were skipped. Prompt 8 uses deterministic evidence selection and consumes no provider quota. The browser exercised refresh, dismissal, saved path progress, review scheduling, explorer navigation and a mobile overflow check. Live Neon reported `0006_proactive (head)`; the local API returned HTTP 200 for readiness and the dashboard reported ready.

Suggestions cover a bounded sample. Repeated terms signal possible connections. Only saved dependency edges establish prerequisites. Manual path edits and review feedback persist. Background refresh uses the running API process and resumes on a subsequent dashboard visit.

## Memory and Intelligence improvement pass · 29 November 2026

The editor originally submitted only memory text, and its API excluded project and category updates. The dashboard counted individual words, its comparison action discarded the selected insight, learning steps generally followed document titles, and scheduled reviews had no record of the action that set the date.

Memory now supports explicit assignment, reassignment and removal through integrated forms, paginated project candidates and named source links. Documents can be assigned individually or in an atomic batch. Chat can inspect local retrieval and assembled context without invoking Gemini or creating a turn. Explorer connects stored source references, project membership, structured facts, chunks, insights and learning paths. The comparison panel follows the selected evidence. Curated curricula, source-based study steps, coverage labels, editable checkpoints, schedules and review history are documented in [the Intelligence guide](PROACTIVE.md).

Important backend changes are in `api/routes/{memory,records,dialogue,proactive}.py`, `services/{memory,dialogue,retrieval_preview,proactive,topics,curriculum,graph_context}.py`, `ai/conversation.py` and `models/proactive.py` under `backend/app`. Frontend changes cover the Memory, Documents, Chat and Insights pages, their memory and chat components, and the Memory and Intelligence styles. Regression coverage is in `backend/tests/test_database.py`, `backend/tests/test_intelligence_workspace.py` and the Chrome suites under `frontend/tests`.

Neon reported `0007_review_events (head)`. The additive migration created the review event table and its index. Existing due dates remain available in Current review schedule. Historical outcomes begin with actions performed after the migration.

The final isolated backend run passed **45 tests**, including migration-to-model parity, project boundaries, source provenance, local preview, boilerplate suppression, comparisons, curriculum editing and review intervals. Three opt-in live Gemini tests were skipped. Python dependency checks, TypeScript, the Vite production build and the three Chrome suites passed. Browser mutations used disposable data. A separate live, read-only Chrome smoke check passed for Memory, retrieval preview, Intelligence and mobile Explorer, and the running API returned HTTP 200 for Neon readiness, coverage, graph and schedule. No live Gemini generation was exercised in this pass.

## Prompt 9 · Final integration and Knowledge Explorer · 29 November 2026

**Ready for a single-user local demo.** Memory and Intelligence share the focus-first Explorer. It displays stored relationships, supports progressive navigation and a paged full graph, wraps long node labels, and opens source evidence. Browser inspection caught a low-contrast selected search result. The final style has an automated contrast check.

Project edits now retain existing assignments. Retrieval preview respects selected document sources, including memories with multiple sources. The extraction worker rechecks privacy settings. Separate-context facts survive conflict resolution, and duplicate relationship requests return a conflict response. The dashboard displays recent documents and Study Tools opens saved learning paths.

| Check | Observed result |
| --- | --- |
| Backend and dependencies | Python dependency check passed. 50 isolated pytest tests passed. The three opt-in live tests were skipped in that run. |
| Final frontend build | TypeScript and Vite production build passed. |
| Browser regression | All four Chrome suites passed on the production build, covering Intelligence, Memory/Search, Chat and Explorer. Tests exercised source navigation, drag-to-pan, zoom/reset, keyboard edge selection, expansion, focus history, type filters, graph retry and readable non-overlapping nodes at 1380, 900 and 375 CSS pixels. Test writes used fixtures or temporary SQLite. |
| Running local app | Vite, API liveness, Neon readiness and Swagger returned HTTP 200. Read-only Chrome opened the live graph of 48 nodes and 49 edges, selected a node and checked the displayed neighbors against the API at desktop width, then verified mobile layout. |
| Live Gemini | A separate opt-in test passed in 55.72 seconds. Using synthetic data in temporary SQLite, it verified a project-memory answer, attribution to the saved memory, and a contextual follow-up. Live document generation and automatic extraction were outside this rerun. |
| Database | Neon reported revision `0007_review_events`. Read-only integrity checks found zero orphaned chunks, messages or relationship edges and zero duplicate active memory groups under the checked grouping. This phase required no migration. |

The full graph loads the selected scope's topology on demand and renders a page at a time. Very large workspace performance and public multi-user deployment remain outside the verified demo scope. See the [Knowledge Explorer guide](PROACTIVE.md#using-the-knowledge-explorer) for the walkthrough and release command.

The major Explorer changes are in [KnowledgeGraph.tsx](../frontend/src/components/memory/KnowledgeGraph.tsx), [GraphCanvas.tsx](../frontend/src/components/memory/GraphCanvas.tsx), [GraphDetails.tsx](../frontend/src/components/memory/GraphDetails.tsx), [graphLayout.ts](../frontend/src/components/memory/graphLayout.ts) and [explorer.css](../frontend/src/styles/explorer.css). Backend integration changes include [the memory routes](../backend/app/api/routes/memory.py), [graph context](../backend/app/services/graph_context.py), [memory extraction](../backend/app/services/memory_extraction.py) and [retrieval preview](../backend/app/services/retrieval_preview.py). Verification is in [the integration tests](../backend/tests/test_final_integration.py), [the Explorer browser suite](../frontend/tests/explorer.mjs) and [the release script](../scripts/verify.ps1).
