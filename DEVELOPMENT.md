# RecallAI development guide

## Architecture and conventions

Read the [master blueprint](docs/MASTER_BLUEPRINT.md) and [progress record](docs/PROGRESS.md) before changing the project. The React browser application runs separately from the FastAPI server. The only current data path is Dashboard shell → health service → shared Fetch client → FastAPI liveness route. Swagger and the OpenAPI document are available in development.

- Put routes, navigation and public browser configuration in `frontend/src/app`. Keep pages concerned with composition and put reusable controls and layouts under `components`.
- Put browser requests in `frontend/src/api`. Use its shared URL, timeout, cancellation and error rules. Add feature folders and generated API types when their first real use arrives.
- Put HTTP transport in `backend/app/api/routes`, validation shapes in `schemas`, persistence in `db` and `models`, record operations in `services`, and settings, safe errors and request logging in `core`. `main.py` wires the app together. Change PostgreSQL structure through reviewed Alembic migrations.
- Keep a route contract consistent across Pydantic, OpenAPI, TypeScript and both clients. Update the applicable tests in the same change.
- Use the design tokens, accessible HTML and labelled controls already used by the shell. Exercise keyboard focus and reduced motion when adding interactions.
- Commit lockfiles and sample configurations. Re-resolve dependencies deliberately and review lockfile changes. Use a separate local environment and keep credentials out of Git, logs, frontend variables, screenshots and bug reports.
- Check existing code before changing it. Preserve established behavior outside the feature you are implementing. Keep each prompt focused, avoid fake data or successful placeholder actions, and document architecture changes and migration impact before making them.
- Run the checkpoint from the root and record expected and observed results in `docs/PROGRESS.md`. Record skipped checks as pending. Resolve failures at the current checkpoint before proceeding.

## Development stages

| Prompt | Outcome |
|---|---|
| 1 | Master blueprint and architecture decisions |
| 2 | Local application foundation |
| 3 | PostgreSQL, migrations, access and core backend contracts |
| 4 | Document upload, extraction, storage and processing |
| 5 | Gemini, embeddings, FAISS and grounded retrieval |
| 6 | Chat, search, summaries, extraction and comparisons |
| 7 | Notes, flashcards, quizzes and conversation management |
| 8 | Complete responsive product interface |
| 9 | Integration, optimization, tests and deployment preparation |

## Bug reports

Include the prompt number, the URL or terminal command, OS and runtime versions, exact steps, expected and observed behavior, and a redacted error or request ID. For layout issues include the browser and viewport width. Keep keys, private document text and full environment files out of the report.

## Prompt 2 file inventory

Each link opens the complete file. The root directory on this Windows machine is `C:\Users\eagle\Downloads\RecallAI`.

| Path | Purpose |
|---|---|
| [`.gitignore`](.gitignore) | Excludes private settings, local dependencies, caches and generated data. |
| [`README.md`](README.md) | Windows setup, launch, verification and troubleshooting. |
| [`DEVELOPMENT.md`](DEVELOPMENT.md) | Architecture, conventions, stage sequence and source index. |
| [`docs/MASTER_BLUEPRINT.md`](docs/MASTER_BLUEPRINT.md) | Authoritative architecture and release scope. |
| [`docs/PROGRESS.md`](docs/PROGRESS.md) | Stage completion and verification ledger. |
| [`scripts/verify.ps1`](scripts/verify.ps1) | Runs the backend and frontend checks from the root. |
| [`frontend/.env.example`](frontend/.env.example) | Public API URL template. |
| [`frontend/package.json`](frontend/package.json) | Frontend dependencies and development commands. |
| [`frontend/package-lock.json`](frontend/package-lock.json) | Exact npm dependency graph. |
| [`frontend/index.html`](frontend/index.html) | Vite HTML entry point and application metadata. |
| [`frontend/tsconfig.json`](frontend/tsconfig.json) | Strict TypeScript settings. |
| [`frontend/vite.config.ts`](frontend/vite.config.ts) | Vite plugins and fixed local port. |
| [`frontend/src/main.tsx`](frontend/src/main.tsx) | Starts React and loads local fonts and styles. |
| [`frontend/src/app/App.tsx`](frontend/src/app/App.tsx) | Router and reduced-motion provider. |
| [`frontend/src/app/config.ts`](frontend/src/app/config.ts) | Central public browser configuration. |
| [`frontend/src/app/navigation.ts`](frontend/src/app/navigation.ts) | Sidebar destinations and release availability. |
| [`frontend/src/app/router.tsx`](frontend/src/app/router.tsx) | Dashboard, feature routes and fallback. |
| [`frontend/src/api/client.ts`](frontend/src/api/client.ts) | Shared typed Fetch transport and API errors. |
| [`frontend/src/api/health.ts`](frontend/src/api/health.ts) | Liveness endpoint and response decoder. |
| [`frontend/src/components/common/ApiStatus.tsx`](frontend/src/components/common/ApiStatus.tsx) | Live connectivity, failure display and retry. |
| [`frontend/src/components/layout/AppShell.tsx`](frontend/src/components/layout/AppShell.tsx) | Top bar, page transitions, mobile dialog and focus. |
| [`frontend/src/components/layout/Sidebar.tsx`](frontend/src/components/layout/Sidebar.tsx) | Brand and shared desktop/mobile navigation. |
| [`frontend/src/pages/DashboardPage.tsx`](frontend/src/pages/DashboardPage.tsx) | Dashboard, quick links and honest library empty state. |
| [`frontend/src/pages/UtilityPages.tsx`](frontend/src/pages/UtilityPages.tsx) | Feature availability and page-not-found states. |
| [`frontend/src/styles/globals.css`](frontend/src/styles/globals.css) | Tailwind integration and reusable visual styles. |
| [`backend/.env.example`](backend/.env.example) | API service defaults and explicit local origins. |
| [`backend/pyproject.toml`](backend/pyproject.toml) | Backend test discovery settings. |
| [`backend/requirements.txt`](backend/requirements.txt) | Supported runtime dependency ranges. |
| [`backend/requirements-dev.txt`](backend/requirements-dev.txt) | Supported test dependency ranges. |
| [`backend/requirements.lock`](backend/requirements.lock) | Pinned runtime dependencies. |
| [`backend/requirements-dev.lock`](backend/requirements-dev.lock) | Pinned runtime and test dependencies. |
| [`backend/app/__init__.py`](backend/app/__init__.py) | App package marker. |
| [`backend/app/__main__.py`](backend/app/__main__.py) | Settings-aware Uvicorn launcher. |
| [`backend/app/main.py`](backend/app/main.py) | FastAPI factory, lifespan and middleware wiring. |
| [`backend/app/api/__init__.py`](backend/app/api/__init__.py) | API package marker. |
| [`backend/app/api/router.py`](backend/app/api/router.py) | Collects API routers. |
| [`backend/app/api/routes/__init__.py`](backend/app/api/routes/__init__.py) | Route package marker. |
| [`backend/app/api/routes/health.py`](backend/app/api/routes/health.py) | Reports API process liveness and version. |
| [`backend/app/core/__init__.py`](backend/app/core/__init__.py) | Core package marker. |
| [`backend/app/core/config.py`](backend/app/core/config.py) | Pydantic environment settings and origin validation. |
| [`backend/app/core/exceptions.py`](backend/app/core/exceptions.py) | Safe structured exceptions and validation errors. |
| [`backend/app/core/logging.py`](backend/app/core/logging.py) | Application log format and levels. |
| [`backend/app/core/requests.py`](backend/app/core/requests.py) | Request IDs, timing and unexpected error handling. |
| [`backend/app/schemas/__init__.py`](backend/app/schemas/__init__.py) | Response schema package marker. |
| [`backend/app/schemas/common.py`](backend/app/schemas/common.py) | Health and error response types. |
| [`backend/tests/test_foundation.py`](backend/tests/test_foundation.py) | Startup, Swagger, CORS, liveness and error tests. |

## Prompt 3 files

`backend/app/db` defines the ORM base and pooled engine. `backend/app/models` contains Workspace, Document, Conversation and Message. `backend/app/services/records.py` owns metadata operations, while `backend/app/api/routes/records.py` exposes the permitted CRUD routes. `backend/app/schemas/records.py` validates the wire format. `backend/migrations/versions/0001_core.py` is the first reviewed schema change. `backend/tests/test_database.py` checks the migration and API in isolated SQLite databases. The [database setup guide](docs/DATABASE_SETUP.md) covers Neon configuration and live checks.

## Prompt 4 files

`backend/app/storage/local.py` stores originals under generated names. `backend/app/processors/extract.py` parses PDF, DOCX and TXT. `backend/app/services/documents.py` validates and processes uploads, and `backend/app/api/routes/upload.py` exposes the multipart route. `backend/migrations/versions/0002_document_content.py` adds extracted text and PDF page metadata. `frontend/src/pages/DocumentsPage.tsx` and `frontend/src/api/documents.ts` provide the library and upload client. `backend/tests/test_upload.py` covers supported and rejected files with temporary storage.

## Prompt 5 files

Created under `backend/app`: `ai/chunking.py`, `ai/embeddings.py`, `ai/gemini.py`, `ai/generation.py`, `retrieval/faiss_store.py`, `models/chunk.py`, `services/intelligence.py`, and `api/routes/intelligence.py`. Added `backend/migrations/versions/0003_intelligence.py` and `backend/tests/test_intelligence.py`.

Updated the backend app factory, settings, document model and schema, model registration, API router, upload and record routes, database and upload test fixtures, dependency constraints, both lockfiles and the backend environment example.

## Prompt 7 completion architecture

`backend/app/api/routes/memory.py` owns explicit memory and conflict endpoints. `backend/app/api/routes/knowledge.py` composes the existing semantic document retrieval, memory ranking, and keyword matches. `backend/app/services/dialogue.py` enforces conversation project scope. Migration `0005_memory_completion` adds nullable project associations and memory revision history. The Memory graph uses real API links, and the document library assigns projects. Keep schema changes migration based and preserve the isolated SQLite tests and opt-in live Gemini tests in `backend/tests`.

Created under `frontend/src`: `api/intelligence.ts`, `components/common/IndexStatus.tsx`, `pages/IntelligencePage.tsx` and `styles/intelligence.css`. Updated the frontend API client, document type, document library and router. The Stage 5 verifier, README, blueprint checkpoint and progress ledger track this stage. See the [intelligence guide](docs/INTELLIGENCE.md) for contracts, settings, limitations and Windows commands.
