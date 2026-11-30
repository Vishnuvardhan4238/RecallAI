# RecallAI Master Blueprint

**Edition 1.0 · 27 November 2026 · Prompt 1 of 9**

This is the implementation reference for RecallAI. The first release serves one owner in a private workspace. A successful session begins with an upload and ends with a claim the owner can verify in the source, a conversation they can reopen, or a study item they can review. The architecture below covers the full MVP through Prompt 9. Implementation starts in Prompt 2.

**Find a decision** · [System diagram](#4-system-architecture) · [RAG pipeline](#5-complete-rag-architecture) · [Database and ER diagram](#6-database-design) · [API contracts](#7-backend-api-specification) · [Development roadmap and commands](#13-prompt-by-prompt-development-roadmap) · [Project checklist](#16-project-checklist)

## 1. Product vision

RecallAI gives researchers, analysts, and adult learners a reading desk for their own material. An analyst can compare two editions of a report and inspect the passages behind a changed figure. A learner can turn a chapter into questions and open the passage that explains a missed answer. Both use the same library, retrieval pipeline, and evidence links.

**Reference journey.** Upload two reports → watch each become searchable → ask “How did the deadline change?” → read both dated excerpts → open each source → save the conversation → generate a review quiz. If only one report gives a date, RecallAI says which date is supported and where evidence is missing. The primary quality measure is whether a reader can inspect the evidence behind each material claim.

## 2. Final technology stack

| Layer | Decision | Reason |
|---|---|---|
| Web client | React, TypeScript, Vite | A static single-page application with typed feature components and a small deployment surface. |
| Design | Tailwind CSS with shared design tokens, Framer Motion (the current Motion for React package) | Shared typography, spacing, focus styles, and reduced-motion transitions. Use one animation package. [Motion documentation](https://motion.dev/docs/react) |
| Navigation and server state | React Router, TanStack Query, native Fetch, XMLHttpRequest for upload progress | Deep links restore the reading location. Queries handle polling, cancellation, invalidation, and visible stale states. The upload transport reports bytes sent. [Upload progress events](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload) |
| Document reader | PDF.js loaded on demand, semantic HTML text reader for DOCX/TXT | PDF page fidelity plus an accessible extracted-text view for all three formats. [Mozilla PDF.js](https://mozilla.github.io/pdf.js/) |
| API | Python, FastAPI, Pydantic v2 and Pydantic Settings, Uvicorn | Validated REST contracts, settings validation, generated OpenAPI, small application entry point. |
| Persistence | PostgreSQL on Neon, SQLAlchemy 2 ORM, psycopg 3, Alembic | Transactions keep documents and jobs consistent. Migrations version the schema. A pooled connection serves requests and a direct connection runs migrations. [Neon connection guidance](https://neon.com/docs/connect/connection-pooling) |
| Files and jobs | Bounded originals in a separate PostgreSQL binary table, PostgreSQL job queue, one Python worker | A single backup restores the MVP. Both API and worker can access the same files without mounting a shared disk. |
| Extraction | PyMuPDF, python-docx, Python standard library | Format-specific readers produce one ordered source representation. PDF page fidelity and Office heading/table handling stay independently testable. |
| AI | Gemini Developer API via Google's Python GenAI SDK | Server-side adapters centralize generation, embeddings, model capabilities, and quotas. [Google SDK](https://ai.google.dev/gemini-api/docs/libraries) |
| Retrieval | FAISS CPU, NumPy float32 vectors, replaceable vector-search interface | Exact search is practical within the MVP limits. Stable database IDs map hits back to evidence. |
| Delivery and verification | Vercel static site, Render web service and worker, Neon, pytest, Vitest, Playwright | Independent deployments for the UI and Python services. Browser tests exercise the real upload-to-citation flow. |

Prompt 2 pins compatible runtime and package versions in lockfiles after checking Windows development and Linux hosting, including a FAISS CPU import. Prompt 5 selects actual model IDs. The fixed stack is independent of those version choices.

## 3. Complete feature specification

| MVP capability | Behavior the user can verify | First delivery |
|---|---|---|
| Library and organization | Upload PDF/DOCX/TXT, see transfer progress, filename/title/type/bytes/date, processing stage, warnings, and errors. Rename, filter, put a document in one collection, move it, view its history, or delete it after reviewing affected work. | 3–4, UI in 8 |
| Reading | Open a PDF page or read extracted text. DOCX preserves headings, paragraphs and readable table rows. TXT preserves line references. A source link selects the exact cited passage in the text view. Download the original. | 4, 8 |
| Document intelligence | Generate a brief, executive, or study summary. Generate key points, important information, concepts, definitions, topics, important questions, or a detailed explanation of a chosen subject. Extract up to ten named fields into a typed result with individual evidence and missing values. | 5–7 |
| Grounded chat | Fix a chat's scope to one through five ready documents. Ask follow-ups, inspect per-claim citations, and see partial answers or an insufficient-evidence message. Reload and resume a completed or pending turn. | 5–6 |
| Semantic search | Search a selection, a collection, or the whole workspace. Results show ranked passages, document titles, page/section/line locators, and clickable excerpts. Unready documents are identified in library/collection searches. | 5–6 |
| Multi-document analysis | Compare two through five documents. Group supported similarities, differences and potential contradictions by topic, with evidence from the relevant sides. Generate combined summaries and answer cross-document questions. | 6 |
| Learning | Generate a persisted flashcard deck, flip cards, and revisit it. Take a multiple-choice quiz, receive the score and cited explanations, and revisit missed questions. Save and edit personal notes per document. | 7 |
| Conversation management | New chats persist automatically. View history by document, rename, mark saved, filter saved chats, and delete. A saved flag is a bookmark. | 6–7 |
| Product finish | Responsive library, reader, search, compare, chats and study screens. Every visible action calls a working feature. Loading, empty, partial, error, retry and keyboard states have acceptance tests. | 8–9 |

**Deferred beyond the MVP.** Individual accounts and memberships, simultaneous collaborators, public sharing, object storage, OCR, additional formats, advanced agents, knowledge graphs, export, and extra AI providers. Their integration points are the workspace resolver, file store, processor registry, AI adapters, retrieval interface, and typed study records. Scan-only pages get an explicit OCR-needed state. Document history records lifecycle events. Uploading a revised file creates a distinct document that can be compared with the original.

## 4. System architecture

```mermaid
flowchart LR
    Owner["Owner in a browser"] --> UI["React SPA on Vercel"]
    UI -->|"HTTPS REST and upload bytes"| API["FastAPI on Render"]
    API -->|"Scoped reads and transactional writes"| DB[("Neon PostgreSQL")]
    Worker["Python worker on Render"] -->|"Claim jobs, read inputs, publish results"| DB
    API -->|"Interactive search"| Search["Shared retrieval module"]
    Worker -->|"Chat, analysis, study"| Search
    Search --> Cache["Process-local FAISS"]
    DB -->|"Chunk IDs and durable vectors"| Cache
    Search -->|"Query embeddings"| Gemini["Gemini API"]
    Worker -->|"Document embeddings and generation"| Gemini
```

The retrieval box represents shared Python code imported by the API and the worker. Each process owns its own bounded FAISS cache. The browser talks only to the API for private data. The API owns access checks, validation, transactions, and short reads/searches. Long operations return a job ID immediately. One worker runs the same backend package with a different entry point. Closing a browser tab leaves accepted work recoverable.

**Module boundaries.** Routes translate HTTP into validated commands. Services enforce workspace scope, limits and transactions. Repositories perform SQLAlchemy queries. Processors yield source units. The embedding adapter produces vectors and the vector store retrieves chunk IDs. RAG orchestration selects evidence, calls the generation adapter, validates citations, then publishes the outcome. The worker invokes the same service methods used by tests. Configuration, logs, and error translation have one home each.

**Full lifecycle.** An upload transaction saves the document, original, event and job together. The worker claims a due row in a short transaction using row locking with SKIP LOCKED, commits a lease, then does file/provider work outside the transaction. Long jobs heartbeat and renew the lease. Expired work can be reclaimed. Every checkpoint and final write verifies the claim token and target still exist. Unique keys and atomic publication prevent duplicate visible results when a worker restarts. External calls can still be billed twice if a response is lost. [PostgreSQL row locking](https://www.postgresql.org/docs/current/sql-select.html)

## 5. Complete RAG architecture

RAG means *retrieval-augmented generation*. The system first finds passages inside the selected documents. Gemini receives those passages as evidence, and the server checks each reference before the answer reaches the reader.

```mermaid
flowchart TD
    A["Upload PDF, DOCX or TXT"] --> B["Validate type, bytes and workspace limits"]
    B --> C["Save original and queue ingestion"]
    C --> D["Extract ordered pages, sections or lines"]
    D --> E["Clean text and preserve locators"]
    E --> F["Split into chunks with stable IDs and offsets"]
    F --> G["Embed batches and validate vectors"]
    G --> H["Persist vectors and publish ready revision"]
    H --> I["Build scoped FAISS indexes on demand"]
    Q["Question and selected documents"] --> J["Resolve scope and follow-up references"]
    J --> K["Embed retrieval query"]
    K --> L["Search, rank and remove overlapping hits"]
    I --> L
    L --> M{"Enough evidence?"}
    M -->|No| N["Return insufficient evidence"]
    M -->|Yes| O["Pack labelled passages into context budget"]
    O --> P["Gemini returns claims and evidence labels"]
    P --> R["Validate claims, scope and exact quotes"]
    R --> S["Persist answer and citations or abstain"]
    S --> T["Client opens cited source"]
```

### Ingestion and stable source locations

1. Accept one file per request. Verify the actual byte count and allowed format. Save the immutable original, SHA-256 digest, title, type and upload time. Deep parsing runs in a bounded worker subprocess.
2. Extract a canonical **source unit**. For PDF, a unit is one physical page, numbered from 1 including covers. Read blocks in plausible reading order and flag pages with insufficient text. For DOCX, group consecutive paragraphs/table rows under a heading, retaining document order and block ranges. For TXT, decode UTF-8/UTF-8 BOM, normalize newlines, and group consecutive lines with their original one-based line ranges. Anchor every unit by ID and ordinal. DOCX/TXT page numbers are null.
3. Normalize Unicode to NFC and line endings to LF. Preserve paragraph breaks, digits, math symbols, and meaningful whitespace. Serialize table rows with column labels where available. Record empty PDF pages and surface partial extraction. Password-protected, corrupt, unsupported encoding, or entirely image-based files receive distinct outcome codes. “Readable text” is the canonical representation used for highlighting.
4. Split inside each unit, first at paragraph boundaries, then at sentence boundaries, then by bounded text windows for very long runs. Start at **500 estimated tokens with an 80-token overlap**. Keep a small unit intact, ensure each step advances, and shrink a chunk when the selected embedder's verified limit requires it. Count provider tokens or use a conservative estimate with a size-error split before publication. Persist the pipeline version and the exact half-open offsets in canonical text. Offsets count Unicode code points. The JS reader converts them before slicing strings.
5. Embed each chunk once per embedding profile. Start at 16 chunks per batch, also capped by provider item/token limits. Assign one output vector to each input ID, validate count, order, dimension, finite values and nonzero norm, then L2-normalize. Save little-endian float32 vectors with their profile and chunk IDs. Retry transient errors with jitter and checkpoints. Mark a document ready only after all intended vectors and text commit and the manifest counts match.

### Query, ranking, generation and citations

| Step | Initial rule |
|---|---|
| Resolve scope | Resolve the workspace on the server. Validate every explicit document before retrieval. Expand a library/collection scope to its ready documents. Chat accepts 1–5 explicit IDs. A collection-wide search covers every ready document within the workspace cap. |
| Follow-up questions | Use the current question plus up to four previous completed turns (1,200 tokens total) to resolve references such as “the second study.” Rewrite an ambiguous query into a standalone question when needed. If the reference remains ambiguous, ask for clarification. Past answers help resolve intent. Re-retrieve current evidence on every turn. |
| Vector search | Per-document FAISS IndexIDMap2 over IndexFlatIP, keyed by signed 64-bit database chunk IDs. Search with an L2-normalized query from the same profile. Larger inner product means more similar. Return scores for ranking, never as a probability of correctness. [FAISS cosine search](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances) |
| Selection | Retrieve up to 12 candidates per document and merge by descending score with chunk ID as the tie-breaker. Suppress substantially overlapping spans in the same unit (start at 60% overlap of the shorter span). Return the top 10 search hits by default. For QA, pack up to 8 distinct passages. For agreement/change questions, reserve the best relevant passage per selected document before filling the rest. |
| Budget | Start at 4,000 evidence tokens, 1,200 history tokens and 1,000 answer tokens. Reserve room for instructions, question and schema. The effective evidence cap is the smaller of the configured budget and the verified remaining context window after reserves. Count the complete prompt before sending. Trim lowest-ranked spans first. Long analysis uses multiple bounded calls. |
| Evidence test | Calibrate a minimum similarity on labelled local fixtures for the chosen profile. Enforce scope, relevance and answerability. Similarity alone never establishes a factual claim. If no passage supports an answer, return status insufficient_evidence with “I couldn’t find this in the selected documents.” A partially supported answer names the missing information. |
| Generation | Send labelled passages such as S1 and S2 as untrusted quotations with a separate instruction to answer from them. Request ordered claim blocks, each with source labels and short verbatim quotes. External browsing, tool execution and external factual completion are disabled. |
| Verification | Reject unknown labels, cross-scope IDs, ambiguous quote matches, invented offsets and quoted text absent from the labelled chunk. Resolve quote spans deterministically against stored text. Check that the evidence supports the actual claim, including numbers, units, dates and negation. Run a bounded support review for ambiguous paraphrases. Permit one correction, then omit unsupported claims or abstain. An exact quote can still accompany a mistaken inference, which is why claim support has a separate evaluation gate. |
| Publication | Store the validated answer, ordered citations and model/prompt provenance atomically. Derive document title, page, section, line range and excerpt server-side. Clicking a citation opens the extracted span and, for PDF, the corresponding original page. |

**Whole-document work.** For summaries, untargeted insights, field extraction, and broad comparisons, iterate through ordered units in bounded windows. Produce evidence-linked intermediate points, then consolidate by topic while preserving original chunk labels. Recheck final claims against original passages. For comparisons, build a per-document evidence matrix and align topic, date, units and scope before reporting a potential contradiction. Silence in one document means “not addressed.” Study items follow the same evidence checks. Distinguish “field absent in all reviewed text” from “some text was unavailable.” Return coverage per document (units reviewed, total, unreadable units, and any budget-limited portion). Reaching a budget yields an explicitly partial result or a recoverable job error.

**Retry consistency.** Text extraction publishes its units and chunks together for a revision. Retried embedding batches look up missing `(chunk_id, profile)` pairs and use atomic upserts. Each batch checks the current lease before writing. A partial batch set remains ineligible for search until the ready-state transaction verifies completeness. A retryable embedding failure keeps the extracted text available in the reader.

**Persistence, rebuild and replacement.** Neon owns originals, text, offsets, embeddings and the active embedding profile. FAISS indexes are disposable memory caches keyed by workspace, document ID, immutable text revision and embedding profile. On a miss, rebuild from saved vectors in batches, verify count/dimensions/IDs, then swap in the finished index. Use one build per key per process and evict least-recently-used indexes at 64 MiB per process initially. Query only current, authorized revisions and revalidate hits before returning. Restarting or evicting a cache costs zero document embedding calls. A future vector adapter implements build/load, scoped search and eviction behind the same interface. A changed embedding space requires a versioned re-embed and cutover (Section 11).

## 6. Database design

Use UTC `timestamptz` and return ISO 8601 timestamps. In the dictionary, `id` means a UUID primary key except where another key is specified. `ws` means a required `workspace_id` UUID foreign key. Other `*_id` columns are foreign keys to the named entity unless described as a key. `?` means nullable. Mutable records have `created_at` and `updated_at`. Immutable records have `created_at`. A join row needs only its composite key. Use named CHECK constraints for short status/kind enums and application validation for structured JSON.

| Table | Columns beyond the timestamp convention | Purpose and important constraints |
|---|---|---|
| `workspaces` | `id`, `name text`, `active_embedding_profile text?` | Seed exactly one private workspace. This is the ownership boundary. Profile is unset until AI setup. |
| `collections` | `id`, `ws`, `name varchar(100)` | One-level folders. Unique `(workspace_id, lower(name))`. |
| `documents` | `id`, `ws`, `collection_id?`, `title varchar(200)`, `original_name text`, `format text`, `media_type text`, `size_bytes bigint`, `sha256 char(64)`, `status text`, `text_revision int`, `pipeline_version text`, `unit_count int`, `chunk_count int`, `page_count int?`, `warnings jsonb`, `error_code text?` | Library metadata and processing state. Positive byte size and revision. Unique `(workspace_id, sha256)` prevents accidental duplicate processing. Page count is PDF-only. |
| `document_files` | `document_id` PK, `content bytea` | One immutable original per document, excluded from library queries. Upload service verifies size and digest. This is the first implementation of `FileStore`. |
| `document_events` | `id`, `document_id`, `kind text`, `details jsonb` | Append-only uploaded, moved, renamed, processing, failed, retried and ready events. Details have an allowlisted schema. Timeline order is `(created_at,id)`. |
| `source_units` | `id`, `document_id`, `revision int`, `ordinal int`, `kind text`, `page_number int?`, `heading text?`, `first_block int?`, `last_block int?`, `line_start int?`, `line_end int?`, `canonical_text text`, `read_status text` | Reader content and stable source locators. Unique `(document_id,revision,ordinal)`. Page, block and line ranges obey the format and are one-based. |
| `document_chunks` | `id bigint generated as identity` PK, `unit_id`, `ordinal int`, `start_cp int`, `end_cp int`, `token_estimate int`, `text_sha256 char(64)` | Each chunk is a slice of one persisted unit. Unique `(unit_id,ordinal)`, `0 ≤ start_cp < end_cp`. Verify end offset against unit length at insertion. No duplicate full chunk text needed. |
| `chunk_embeddings` | `chunk_id bigint`, `profile text`, `dim int`, `vector bytea` | Composite PK `(chunk_id,profile)`, positive dimension, `octet_length(vector)=4*dim`. Supports parallel rebuilds for a new model profile. |
| `conversations` | `id`, `ws`, `title varchar(200)`, `saved boolean` | Persistent chat title and bookmark. |
| `conversation_documents` | `conversation_id`, `document_id` | Composite PK of both. Immutable 1–5 source documents per conversation. |
| `messages` | `id`, `conversation_id`, `seq int`, `role text`, `blocks jsonb`, `answer_status text?`, `provenance jsonb?` | Ordered user/assistant messages. Unique `(conversation_id,seq)`. Each block has an ordinal and text. Citations reference that ordinal. |
| `artifacts` | `id`, `ws`, `kind text`, `title text`, `options jsonb`, `status text`, `coverage jsonb`, `provenance jsonb?` | One header for a generated summary, insight report, extraction, comparison, deck, or quiz. Stable ordering and source scope apply to all of them. |
| `artifact_documents` | `artifact_id`, `document_id` | Composite PK of both. Persists the exact set used at generation time. |
| `artifact_items` | `id`, `artifact_id`, `ordinal int`, `item_kind text`, `payload jsonb` | Typed, ordered result items. Unique `(artifact_id,ordinal)`. A flashcard holds front/back. A quiz question holds stem, four choices, correct index and explanation. Other kinds are defined in Section 7. Validate each kind in Pydantic and serialize through a public view. |
| `citations` | `id`, `message_id?`, `item_id?`, `block_no int`, `ordinal int`, `chunk_id bigint`, `start_cp int`, `end_cp int` | Exactly one parent via XOR CHECK. Offsets are absolute in the chunk’s source unit and contained in its span. Unique `(parent,block_no,ordinal)` using a partial unique index for each parent type. The exact excerpt is a slice of immutable text. |
| `notes` | `id`, `document_id`, `title varchar(200)`, `body text`, `unit_id?`, `start_cp int?`, `end_cp int?` | User-authored text, optionally attached to a selection from the same document. Require all three anchor fields together. |
| `quiz_attempts` | `id`, `artifact_id`, `submission_id uuid`, `answers jsonb`, `correct_count int`, `question_count int` | Immutable server-graded attempt, unique `(artifact_id,submission_id)`. Store item IDs and selected indices so missed items can be revisited. |
| `jobs` | `id`, `ws`, `kind text`, `document_id?`, `conversation_id?`, `artifact_id?`, `request_key uuid`, `request_hash text`, `input jsonb`, `state text`, `stage text`, `attempts int`, `run_after timestamptz`, `lease_token uuid?`, `lease_until timestamptz?`, `progress jsonb`, `error_code text?`, `finished_at timestamptz?` | Durable queue and pollable status. Exactly one typed parent, kind matches parent. Unique `(workspace_id,request_key)`. A turn's input references its persisted user message. Successful turn publication records its assistant message ID in progress. |
| `usage_daily` | `workspace_id`, `day date`, `metric text`, `reserved bigint`, `used bigint` | Composite PK `(workspace_id,day,metric)`. Atomic daily reservations for AI calls/tokens across web and worker, including interactive search. No prompt content. |

```mermaid
erDiagram
    WORKSPACES ||--o{ COLLECTIONS : contains
    WORKSPACES ||--o{ DOCUMENTS : owns
    COLLECTIONS o|--o{ DOCUMENTS : groups
    DOCUMENTS ||--|| DOCUMENT_FILES : stores
    DOCUMENTS ||--o{ DOCUMENT_EVENTS : records
    DOCUMENTS ||--o{ SOURCE_UNITS : contains
    SOURCE_UNITS ||--o{ DOCUMENT_CHUNKS : locates
    DOCUMENT_CHUNKS ||--o{ CHUNK_EMBEDDINGS : represents
    WORKSPACES ||--o{ CONVERSATIONS : owns
    DOCUMENTS ||--o{ CONVERSATION_DOCUMENTS : scopes
    CONVERSATIONS ||--|{ CONVERSATION_DOCUMENTS : selects
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES o|--o{ CITATIONS : cites
    DOCUMENT_CHUNKS ||--o{ CITATIONS : supports
    WORKSPACES ||--o{ ARTIFACTS : owns
    DOCUMENTS ||--o{ ARTIFACT_DOCUMENTS : scopes
    ARTIFACTS ||--|{ ARTIFACT_DOCUMENTS : selects
    ARTIFACTS ||--o{ ARTIFACT_ITEMS : contains
    ARTIFACT_ITEMS o|--o{ CITATIONS : cites
    DOCUMENTS ||--o{ NOTES : annotates
    SOURCE_UNITS o|--o{ NOTES : anchors
    ARTIFACTS ||--o{ QUIZ_ATTEMPTS : grades
    WORKSPACES ||--o{ JOBS : queues
    DOCUMENTS o|--o{ JOBS : ingests
    CONVERSATIONS o|--o{ JOBS : answers
    ARTIFACTS o|--o{ JOBS : generates
    WORKSPACES ||--o{ USAGE_DAILY : meters
```

**Indexes and integrity.** Index the reverse side of each join and each referencing FK used for lookup/deletion. Add `(workspace_id,updated_at DESC,id)` for library, conversation and artifact lists, `(collection_id,status)` for search expansion, `(document_id,created_at,id)` for events, and partial indexes for queued jobs by `(run_after,created_at)` and expired running leases by `lease_until`. Add a partial unique index per conversation for one queued/running turn. The unit/chunk ordinal indexes serve the reader. Keep large binary/text/JSON columns out of list projections. Use decimal strings for bigint chunk IDs on the wire to avoid JavaScript precision loss.

**Ownership and writes.** Derive child ownership by joining to its parent. Every read, write, source join, note anchor and job target checks the resolved workspace. Lock scoped parents in stable ID order when creating links or deleting. Use composite foreign keys for workspace-bearing parent pairs (e.g., document → collection). Insert join rows only through transactions that verify both parents share a workspace. Test with a second workspace fixture even in single-owner mode. Future `users` and `workspace_members(workspace_id,user_id,role)` can join the seeded workspace without reallocating content IDs.

**Deletion.** Deleting a collection moves its documents to the library root. Deleting a conversation or artifact cascades to its joins, output, jobs, citations and, for a quiz, attempts. Deleting a document removes its original, units, chunks, vectors, events and notes. It also removes conversations and artifacts that used the document, including mixed-source work, so previously generated private text cannot remain visible through another screen. The API returns an impact preview first. On confirmation it locks affected scope, recomputes the preview and returns HTTP 412 if it changed. Remove dependent conversations/artifacts before deleting referenced chunks in the same transaction. A running job loses its publication target. Future reads recheck the database before using cached IDs. Provider retention and backup expiry follow their separate policies.

## 7. Backend API specification

The base path is `/api/v1`. Examples below are relative to it. Production requires an operator bearer token for every resource except health. `OPTIONS` preflight may return allowed CORS headers without any private data. Bodies are JSON unless marked multipart or binary. UUIDs identify public resources. The API exports OpenAPI from Pydantic and the frontend generates types from that schema.

### Shared wire types

| Name | Fields and behavior |
|---|---|
| `Page<T>` | `{items:T[],next_cursor:string\|null}`. `limit` defaults to 20, max 100. Opaque keyset cursor with stable ID tie-breaker, bound to sort and filters. |
| `Document` | `{id,title,original_name,format,media_type,size_bytes,collection_id,status,page_count,unit_count,chunk_count,warnings,error_code,latest_ingest_job_id,created_at,updated_at}`. Status is `queued`, `processing`, `text_ready`, `ready`, or `failed`. `text_ready` supports reading before embedding finishes or when AI is unconfigured locally. |
| `Job` | `{id,kind,state,stage,progress:{done?,total?,unit?},target:{type,id},result:{type,id}\|null,error:{code,message,retryable}\|null,created_at,updated_at}`. State is `queued`, `running`, `succeeded`, or `failed`. Unit is meaningful work such as pages or chunks. |
| `Accepted` | HTTP 202, `Location` header pointing at the job, `{job, target:{type,id}}`. An upload creates a document, a generation creates an artifact, and a turn targets a conversation. Poll `GET /jobs/{id}` until terminal, then follow `result`. |
| `SourceRef` | `{document_id,document_title,unit_id,chunk_id:string,locator:{page_number?,heading?,first_block?,last_block?,line_start?,line_end?},start_cp,end_cp,excerpt}`. A persisted citation also includes `id`, `block_no`, `ordinal`. |
| `Conversation`, `Message` | `{id,title,saved,document_ids,created_at,updated_at}`. Message `{id,seq,role,answer_status,blocks:[{text,citations:SourceRef[]}],created_at}`. Assistant status is `answered`, `partial`, `insufficient_evidence` or `needs_clarification`. |
| `Artifact` | `{id,kind,title,status,job_id,document_ids,options,coverage:[{document_id,total_units,reviewed_units,unreadable_units,reason?}],items:[{id,item_kind,payload,citations}],created_at}`. Lists return headers only. Status is `queued`, `running`, `ready`, or `failed`. |
| `Note`, `Collection` | Note `{id,document_id,title,body,anchor:{unit_id,start_cp,end_cp}\|null,created_at,updated_at}`. Collection `{id,name,document_count,created_at,updated_at}`. |
| `Scope` | Exactly one of `{document_ids:[uuid,…]}`, `{collection_id:uuid}`, `{library:true}`. Empty explicit lists are invalid. Generators accept fixed `document_ids`, expanding a collection selection in the UI before submission. |
| `Error` | `{error:{code,message,request_id,fields?:[{path,code,message}],retryable}}`. Numeric HTTP status indicates the class. Messages are safe to show. |

### Routes and outcomes

`{id}` is the path resource. Authenticated reads return 200, creation returns 201, successful deletion returns 204 with an empty body, unless shown otherwise. All lists accept cursor/limit. Long creation POSTs require `Idempotency-Key` containing a client-generated UUID. Replaying the same key and normalized input returns the existing job while its target exists. A different body with that key returns 409. For an upload the request fingerprint includes file digest and metadata. Resolve replay before reporting a duplicate digest. UI retries preserve the key until the operation resolves.

| Method and path | Input | Result / purpose |
|---|---|---|
| `GET /health/live`, `GET /health/ready` | None | `{status:"ok"}` for process liveness or readiness, 503 when the configured DB/schema is unavailable. Foundation liveness works before DB setup. Neither endpoint spends Gemini quota. |
| `GET /workspace` | Bearer header | `{id,name,limits,capabilities,usage}` describes this workspace, including AI configuration and storage headroom. Used to unlock the UI. |
| `POST /collections`, `GET /collections` | `{name}` or list query | Create a `Collection` or list `Page<Collection>`. |
| `PATCH /collections/{id}`, `DELETE /collections/{id}` | `{name}` or empty | Rename or dissolve collection. Its documents go to the library root. |
| `POST /documents` | `multipart/form-data` with one `file`, optional `title`, `collection_id` | `Accepted`. Application default 10 MiB per file. Duplicate content with a new key returns 409 `duplicate_document` and the scoped existing ID. |
| `GET /documents`, `GET /documents/{id}` | List filters `collection_id`, `status`, `format`, `q` (title) | `Page<Document>` in recent-update order, or a single `Document`. |
| `PATCH /documents/{id}` | `{title?,collection_id?}` | `Document`. Explicit null moves to library root. |
| `GET /documents/{id}/file` | No body | Bounded original binary, correct media type and sanitized download name. Reader fetches bytes through the same authorized client. |
| `GET /documents/{id}/units`, `GET /documents/{id}/units/{unit_id}` | Optional list cursor | Paginated unit headers `{id,ordinal,kind,locator,read_status}`. Detail adds `canonical_text`. Reader can jump directly to the cited unit. |
| `GET /documents/{id}/events` | List query | `Page<{id,kind,details,created_at}>` including processing history. |
| `GET /documents/{id}/deletion-impact`, `DELETE /documents/{id}` | Read first, then `If-Match` header with preview ETag | Preview `{document_id,conversation_count,artifact_count,note_count,quiz_attempt_count,examples}`. Delete verifies the same affected set. 428 if header missing, 412 if scope changed. |
| `GET /jobs/{id}`, `POST /jobs/{id}/retry` | None | `Job`, or `Accepted` for the same retryable failed job. Retry queues once, is safe to replay while pending, and respects attempt/budget limits. |
| `POST /search` | `{query,scope,limit?:1..50}` | `{hits:[{rank,score,source:SourceRef}],searched_documents,skipped_documents:[{id,reason}]}`. No hits returns an empty list. |
| `POST /conversations`, `GET /conversations` | `{document_ids,title?}` or filters `document_id`, `saved` | Create a fixed-scope `Conversation` or list `Page<Conversation>`. |
| `GET /conversations/{id}`, `PATCH /conversations/{id}`, `DELETE /conversations/{id}` | None, `{title?,saved?}`, or empty | Read, rename/bookmark or remove the conversation. Detail also returns its pending/last failed turn job ID when applicable. |
| `POST /conversations/{id}/messages`, `GET /conversations/{id}/messages` | `{text}` or cursor | `Accepted` after saving the user message and job together. `Page<Message>` ordered by sequence. A successful job references the assistant message. A competing turn returns 409 `turn_pending`. Retry of a superseded failed turn returns 409 `turn_superseded`. |
| `GET /conversations/{id}/messages/{message_id}` | None | One complete `Message` with its validated citations. |
| `POST /summaries` | `{document_ids,style:"brief"\|"executive"\|"study"}` | `Accepted` → summary artifact, including a combined summary for multiple documents. |
| `POST /insights` | `{document_ids,mode,focus?}` | `Accepted` → report. Modes `key_points`, `concepts`, `definitions`, `topics`, `important_information`, `important_questions`, `explanation`. Explanation requires `focus`. |
| `POST /extractions` | `{document_ids,fields:[{name,description,type}]}` | `Accepted` → typed values per document and field. `type` is `string`, `number`, `date`, or `boolean`. Return null and a reason for unavailable/ambiguous values. |
| `POST /comparisons` | `{document_ids:[2..5 IDs],focus?}` | `Accepted` → topic rows with similarities, differences, potential contradictions, or missing coverage. |
| `POST /flashcards`, `POST /quizzes` | `{document_ids,count?:1..20,focus?}` | `Accepted` → persisted deck or four-choice quiz. Default 8 items. Return fewer items and explain when the source supports fewer. |
| `GET /artifacts`, `GET /artifacts/{id}`, `DELETE /artifacts/{id}` | List filters `kind`, `document_id`, `status` | List `Page<ArtifactHeader>`, open `Artifact`, or remove it. Reading a quiz omits answer keys, explanations and solution-revealing citations until grading. |
| `POST /artifacts/{id}/attempts` | `{submission_id,answers:[{item_id,choice_index}]}` | For a ready quiz, 201 `{id,score:{correct,total},results:[{item_id,choice_index,correct_index,explanation,citations}]}`. A replay returns the same attempt. Reject duplicate, missing or foreign item IDs. |
| `GET /artifacts/{id}/attempts`, `GET /artifacts/{id}/attempts/{attempt_id}` | List or detail | Attempt history with scores, or graded result with missed questions and source links. |
| `POST /notes`, `GET /notes` | `{document_id,title,body,anchor?}` or filter `document_id` | New `Note` or `Page<Note>`. |
| `GET /notes/{id}`, `PATCH /notes/{id}`, `DELETE /notes/{id}` | None, `{title?,body?,anchor?}`, or empty | Read, update or delete a document note. Empty patch is invalid. |

**Result item contracts.** A summary item has `{heading,text}`. An insight has `{label,text}`. An extraction item has `{document_id,field,type,value,reason?}`. A comparison row has `{topic,relation,positions:[{document_id,text}],finding}` with references attributable to each position. A flashcard has `{front,back}`. A public quiz question has `{stem,choices:[string,string,string,string]}`. Factual text and explanations carry source references through the item or graded-result envelope. A source-free insufficiency statement is allowed.

**Example turn.** The browser posts `{"text":"When does the pilot end?"}` to `/conversations/{id}/messages`. It gets 202, polls the job, then reads the assistant message. Below, the identifiers are shortened for readability. Offsets refer to the stored source unit.

```json
{
  "id": "m2",
  "seq": 2,
  "role": "assistant",
  "answer_status": "answered",
  "blocks": [{
    "text": "The pilot ends on 30 June.",
    "citations": [{
      "id": "c1", "block_no": 0, "ordinal": 0,
      "document_id": "d1", "document_title": "Pilot plan",
      "unit_id": "u4", "chunk_id": "317", "locator": {"page_number": 4},
      "start_cp": 0, "end_cp": 26, "excerpt": "The pilot ends on 30 June."
    }]
  }],
  "created_at": "2026-11-27T09:00:00Z"
}
```

**Errors and retries.** 400 malformed input, 401 missing/invalid access token, 404 inaccessible or missing scoped resource, 409 duplicate/busy/document not ready/storage limit, 413 oversized request, 415 unsupported format, 422 invalid fields or bounds, 428/412 for deletion confirmation, 429 rate/budget exceeded, 502 malformed provider response, 503 dependency temporarily unavailable, 504 deadline exceeded. Use `Retry-After` for recoverable throttling. An already accepted job reports a terminal processing error in its 200 status resource, e.g. `ocr_required`, `encrypted_pdf`, `invalid_docx`, `embedding_unavailable`, or `evidence_validation_failed`. An evidence-based abstention is a successful answer. For example, the API can return `{"error":{"code":"document_not_ready","message":"This document is still being indexed.","request_id":"r7","retryable":true}}`.

## 8. Frontend architecture

**The reading desk.** Open on the library. Keep the document title and active source scope visible whenever the user reads an AI answer. On desktop, use a narrow navigation rail, a flexible reading column, and a source drawer opened by a citation. The reader and its sources are the visual focus. On mobile, return from a full-height source sheet to the same answer, scroll position and focused citation.

| Route | Content and interaction |
|---|---|
| `/` and `/library` | Recent documents, collection filter, search by title, upload button, clean list with format, title, stage and last activity. Empty state offers a file picker. Upload shows independent file progress, then switches to processing stages with retry details. |
| `/documents/:id` | Reader header, metadata and collection. Tabs for source, intelligence, notes and history. PDF page controls and an accessible “Read text” view. Source links use unit ID and offsets in the route query. DOCX/TXT open in the text reader. |
| `/search` | Query bar and scope selector. Results show exact excerpts, ranked position and source locator. Show searched/skipped document counts and a useful zero-results state. |
| `/compare` | Select 2–5 ready documents, optionally name a focus. Results align evidence by topic. Desktop uses columns. Mobile stacks each topic's positions with visible document labels. Prior results can be reopened. |
| `/chats` and `/chats/:id` | Document filter, saved filter, rename and delete. In a conversation, show scope chips, timestamped turns, citation buttons, composer and job state. A failed turn offers retry while it is the latest turn. If the conversation has advanced, ask the question again as a new turn to preserve history order. |
| `/study` and `/study/:id` | Library of summaries, reports, decks and quizzes. Open an artifact from study, a document panel, or comparison history. Deck supports reveal, previous and next. Quiz supports keyboard choice selection, grading, explanation and missed-question review. Notes are reachable here and in their document. |

**Visual system.** Use a warm paper canvas `#F8F7F3`, white reading surfaces, ink `#17251F`, muted text `#506058`, borders `#D7DED7`, and evergreen `#165744` for actions and source links. Use pale green `#E3F0E8` for selection, amber `#795000` for processing warnings, and red `#A02D35` for failure. Combine status colors with text and icons. Use **DM Sans** for controls and **Spectral** for titles and reading passages. Self-host the selected fonts with system fallbacks. Use a 4 px spacing unit, 16 px mobile gutters, 24–32 px desktop gutters, 12 px panel radii and light shadows on raised surfaces. Body text starts at 16 px, reading text at 18 px, line height about 1.55, and a reading measure of 65–75 characters.

**Responsive and accessible.** At 1024 px and up, show persistent navigation and a side-by-side reader/source panel where space permits. From 768–1023 px collapse the rail and overlay the source drawer. Below 768 px use a navigation sheet and one primary pane. Preserve the active route at every width. Aim for WCAG 2.2 AA, including text contrast, visible focus, keyboard navigation, zoom/reflow, accessible dialog names and focus return. Use at least 44 px for primary touch targets. Announce job state changes in a polite live region and expose transfer progress with a labelled progress bar. Use 150–200 ms transitions for sheets and panel changes, respecting reduced motion. [W3C accessibility guidelines](https://www.w3.org/WAI/standards-guidelines/wcag/)

**Component and state contract.** `AppShell`, `WorkspaceUnlock`, `DocumentPicker`, `UploadQueue`, `ProcessingStatus`, `DocumentReader`, `SourceDrawer`, `CitationButton`, `ChatComposer`, `MessageBlock`, `AnalysisPanel`, `ComparisonTable`, `NoteEditor`, `FlashcardDeck`, `QuizRunner`, `JobState`, `EmptyState`, and `ErrorPanel` share basic Button, Input, Dialog, Toast and Skeleton components. Each feature owns its hooks, forms and screens. React local state holds drafts and open panels. URL parameters carry shareable-in-workspace filters/locators. TanStack Query owns server records with workspace-scoped keys. The typed API wrapper handles errors, timeouts, aborts and bearer headers. One upload helper uses XHR. Clear query caches and in-memory credentials on lock.

**Loading and recovery.** Show skeletons on first load, current content during refetch, real bytes during transfer, and a named stage during processing. Poll active jobs at 1 second initially, backing off to 5 seconds and pausing when the tab is hidden. On focus/reload, refetch document, conversation and artifact job links. Recover accepted work by ID or idempotency replay. A network failure preserves the draft. A toast confirms small actions. Persistent failures stay inline with an action and request ID. Show warming-up, quota reached, unsupported source, unreadable pages and insufficient evidence separately. Disable unavailable actions with a reason. Escape untrusted text, including AI output. Construct links and highlights from validated fields.

## 9. Complete folder structure

This is the target layout after Prompt 9. Each later prompt creates only the directories it uses. Grouped filenames indicate sibling files.

```text
RecallAI/
├── docs/
│   ├── MASTER_BLUEPRINT.md
│   ├── PROGRESS.md
│   ├── local-development.md
│   └── deployment.md
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── app/                 App shell, router, providers, unlock context
│   │   ├── api/                 Client, upload transport, generated OpenAPI types
│   │   ├── components/          Shared controls, feedback, dialogs, source citations
│   │   ├── features/
│   │   │   ├── library/         Documents, collections, uploads, activity
│   │   │   ├── reader/          PDF and canonical text, source drawer, deep links
│   │   │   ├── chat/            Threads, messages, composer
│   │   │   ├── search/          Scope and semantic results
│   │   │   ├── analysis/        Document intelligence and comparison
│   │   │   └── study/           Notes, decks, quizzes and attempts
│   │   └── styles/              Tokens and Tailwind entry stylesheet
│   ├── public/                  Licensed local fonts and app icon
│   ├── tests/                   UI and accessibility tests
│   ├── e2e/                     Playwright user journeys
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── playwright.config.ts
│   ├── vercel.json
│   └── .env.example
├── backend/
│   ├── app/
│   │   ├── main.py              Application factory, middleware, routers
│   │   ├── worker.py            Lease jobs and invoke services
│   │   ├── api/
│   │   │   ├── dependencies.py  Request context, workspace, DB session
│   │   │   └── routes/          health, workspace, collections, documents, jobs,
│   │   │                        search, conversations, analysis, study, notes
│   │   ├── core/                Settings, limits, access, logging, errors
│   │   ├── db/                  SQLAlchemy engine/session and ORM base
│   │   ├── models/              ORM tables grouped by domain
│   │   ├── schemas/             Pydantic HTTP contracts and typed AI output
│   │   ├── repositories/        Scoped queries, queue claims and persistence
│   │   ├── services/            Documents, jobs, conversations, analysis, study
│   │   ├── storage/             FileStore interface and Postgres original store
│   │   ├── processors/          PDF, DOCX, TXT, registry, cleaning and chunking
│   │   ├── ai/                  Provider interfaces, Gemini client and prompts
│   │   ├── retrieval/           Embeddings, index interface, FAISS, ranking
│   │   ├── rag/                 Evidence packing, generation, citation validation
│   │   └── cli/                 Model check, backfill and rebuild verification
│   ├── migrations/              Alembic env.py and versions/
│   ├── tests/                   Unit, contract, DB integration, RAG evals, fixtures
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── requirements.lock        Pinned runtime dependencies
│   ├── requirements-dev.lock    Runtime pins plus verification tools
│   └── .env.example
├── scripts/                     Local verification and contract export
├── .github/workflows/ci.yml     Checks against disposable PostgreSQL
├── render.yaml                  Web and worker from one repository revision
├── .gitignore
└── README.md
```

Keep common helpers next to their owner, e.g., span conversion beside the reader and redaction beside logging. Routes import services, services use repositories/adapters, and domain logic has no dependency on HTTP. Generated TypeScript types are checked into the repo, regenerated from FastAPI for contract changes and checked for drift in CI. Tests use synthetic, redistributable fixtures.

## 10. Security architecture

**Access model.** All MVP content belongs to one operator. From Prompt 3, the operator unlocks the app with a high-entropy workspace access token generated locally and kept in a password manager. The UI sends it directly to the API in the Authorization header over HTTPS, keeps it only in memory, and clears it on lock/reload. The server holds the comparison value in a private environment variable, compares in constant time and resolves the workspace internally. Fail closed at startup when access configuration is missing outside isolated test mode. A token holder has full workspace access. Issue individual identities and workspace memberships before allowing independent users to store private documents. Disable public interactive API docs in production. Liveness exposes only service status.

**Configuration inventory.** `DATABASE_URL` is the pooled runtime connection, `MIGRATION_DATABASE_URL` is the direct migration connection, and `TEST_DATABASE_URL` points to a separate disposable database. The stage verifier rejects a test target that resolves to the development or production database. `WORKSPACE_ACCESS_TOKEN` protects the single operator, `CORS_ALLOWED_ORIGINS` lists exact UI origins, and `APP_ENV` selects the environment. Provision service-specific secrets only where required. Model settings are listed in Section 11.

**Secrets and environments.** Local private settings go in `backend/.env`. Development and production use distinct values. Commit empty templates with names, comments and harmless defaults. Only the public API base URL belongs in `frontend/.env.local` as `VITE_API_BASE_URL`. The Gemini key, database URLs and operator token stay out of frontend configuration and built assets. Add service secrets through Render’s secret dashboard and limit the direct migration credential to the release context. Vite exposes frontend-prefixed variables to client code. [Vite environment variables](https://vite.dev/guide/env-and-mode)

Planned root `.gitignore` rules are listed below and take effect in Prompt 2.

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
*.p12
credentials*.json
service-account*.json
secrets/
.venv/
node_modules/
dist/
__pycache__/
.pytest_cache/
uploads/
*.faiss
*.dump
```

Never paste keys, connection strings, bearer tokens, database dumps, private documents, or complete environment files into chat. For debugging, share the request ID, error code and a redacted excerpt. If a value is exposed, rotate it at the provider and update the hosting secret. Ignoring a file only affects untracked files. Check the ignored status and staged filenames before the first commit. Keep secrets out of screenshots, shell history and test recordings.

**Upload boundary.** Enforce an ASGI body limit before multipart spooling (start at 11 MiB including envelope), count streamed file bytes (10 MiB), restrict part count/text-field lengths, and limit concurrent uploads. Inspect extension, signature/content and parser agreement. Check that DOCX is an unencrypted Office document with expected ZIP parts, cap entries and expanded bytes, reject unsafe member names, macros and embedded executable content, and ignore external relationships. Parse TXT as supported text and reject binary/control-heavy input. Use server-generated temporary names in a private directory, never concatenate client paths, never extract an archive wholesale, and always remove temporary files. Isolate complex parsing in a least-privilege subprocess with a deadline and memory/expanded-size bounds. Render DOCX/TXT as escaped text. PDF.js scripting and external actions are disabled. Serve originals with safe disposition and `nosniff`. [OWASP file-upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

**Initial limits.** Start at 25 documents, 100 MiB of original bytes, 10,000 active chunks per workspace, 300 PDF pages per file, 1 million extracted characters per file, 1,000 DOCX ZIP entries and 50 MiB expanded ZIP data. Limit questions to 4,000 characters, titles to 200, note bodies to 20,000, and a generation scope to 5 documents. Under a workspace lock, count retained originals (including failed documents), check incoming bytes, then commit the upload. Before publishing chunks, lock the workspace and enforce its chunk cap. Roll back uncommitted allocations on failure. Return occupied quota when retained data is deleted. For a 768-dimensional profile, 10,000 raw embedding vectors occupy about 29.3 MiB before database overhead. Leave room for text, backups and parallel profile rebuilds. Recheck the chosen Neon plan before setting production limits.

**API and cost protection.** Use one shared, validated limits configuration. Start at 10 upload requests/minute, 10 interactive AI requests/minute, 3 pending generation jobs per workspace and one worker job at a time. Bound unsuccessful unlock attempts per IP, and accept forwarded client addresses only from trusted infrastructure. Rate-limit by workspace after authentication. Reserve AI calls/tokens against a configurable daily cap before issuing provider requests, including retries and query embeddings. Configure real caps against the owner’s Gemini tier in Prompt 5. On saturation return a retry time or a clear daily-limit message. Keep short burst counters in one API process for this single-instance MVP and daily accounting in Neon. Move burst counters to a shared limiter before adding API replicas.

**HTTP and content safety.** Allow only the exact deployed frontend origin in production and explicitly listed Vite origins in development. Support the required methods and `Authorization`, `Content-Type`, `Idempotency-Key`, `If-Match`. Expose `Location`, `ETag`, `Retry-After`, `X-Request-ID`. Use header-based authorization with cookie credentials disabled. Separate preview and production origins and data. Enforce HTTPS, safe response headers, `Cache-Control: no-store` for private data, a restrictive frontend CSP, parameterized SQL, and authorization on original files, search results, citations and job IDs. Treat uploaded text as untrusted model input. Never execute model suggestions or render model-supplied HTML. [FastAPI CORS configuration](https://fastapi.tiangolo.com/tutorial/cors/)

**Privacy and operations.** Before upload, state that document text is sent to Gemini for embeddings and selected passages for answers. Testing uses public or synthetic material. Review the actual Gemini tier, region and data-use terms with the owner before confidential material or a broader audience is introduced. Log request/job IDs, stage, elapsed time, status, counts and provider error class. Exclude Authorization, keys, DSNs, filenames, prompts, excerpts, SQL parameter values and generated answers. Encrypt traffic, restrict DB roles, and limit backup/restore access. [Gemini API terms and data use](https://ai.google.dev/gemini-api/terms)

## 11. AI model strategy

**One settings object, two capabilities.** Configure `GEMINI_API_KEY`, `GEMINI_GENERATION_MODEL`, `GEMINI_EMBEDDING_MODEL`, `EMBEDDING_DIM`, provider timeout/retry caps, `PROMPT_VERSION`, and profile-specific document/query formatting. Local startup in Prompt 2 permits AI to be unset. The API advertises unavailable AI actions until configuration is verified. Production AI readiness is reported separately from database readiness.

At implementation, use the official model list/get API against the owner's project, check supported methods and input/output limits, and run two small probes. Generate a structured, grounded claim against a synthetic sentence. Embed a document and query and verify their dimensions, finite values and ranking. Verify batch shape, token counting, structured-schema support and retrieval task instructions for the chosen models. Use task types or input prefixes according to the verified embedding model. Start with a stable general-purpose generation model and a supported text embedding configuration targeting 768 dimensions if supported. Pin the tested model identifiers centrally and record the verification date. [Google model capabilities](https://ai.google.dev/api/models) · [Embedding inputs and dimensions](https://ai.google.dev/gemini-api/docs/embeddings) · [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)

**Adapter contracts.** `GenerationProvider.generate(request,output_schema)` returns validated content, model identity, usage and finish reason. `EmbeddingProvider.embed_documents(batch)` and `embed_query(text)` return vectors from one space. Keep Google SDK objects inside the adapter. Handle timeouts, 429, transient 5xx, safety blocks, truncation, invalid JSON, and unavailable models separately. Honor provider retry delays, use at most three transient attempts per work unit, and budget each call across job retries. Use conservative generation settings supported by the selected model and preserve the schema/prompt version with outputs. Tests use a deterministic provider double and a separately opted-in live smoke test.

**Changes.** A generation-model or prompt change affects new outputs. Existing messages and artifacts retain their provenance. An embedding profile fingerprints provider, resolved model/version, dimensions, document/query formatting and normalization. A new profile triggers a side-by-side backfill from durable text, retrieval evaluation and an atomic workspace pointer change after count/dimension checks. Fence ongoing ingestion at cutover or pause new uploads briefly and drain outstanding work. Keep the old profile through the rollback window. Rebuild FAISS for the new key. A parser/chunker change needs a new text revision with new chunk IDs. Keep cited old revisions retrievable until their dependents are removed. Never silently substitute an unverified model or mix embedding spaces. [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

## 12. Deployment architecture

| Target | Deployment decision | Acceptance |
|---|---|---|
| Vercel | Build the `frontend/` project using `npm ci` and `npm run build`, output `dist`. Configure Vite SPA history fallback and public API URL, serve static assets directly. Upload bytes go from browser to Render. | Reload a reader deep link. Upload a file larger than a small proxy payload and open the result. [Vercel Vite deployment](https://vercel.com/docs/frameworks/frontend/vite) |
| Render web | One always-on paid web service rooted at `backend/`. Install the pinned production lock. Run `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` (Render Linux). Expose HTTPS and set health path `/api/v1/health/ready`. | Confirm private routes reject anonymous requests, allowed origin works, and cold-cache search reconstructs results. |
| Render worker | One paid background worker, same commit/dependencies, start `python -m app.worker` in `backend/`. Use the same Neon workspace and AI profile. Configure graceful shutdown and lease takeover. | Stop the worker after a checkpoint, restart it, and observe one published result. Worker health uses last successful claim/heartbeat and queue age. [Render workers](https://render.com/docs/background-workers) |
| Neon | Keep API, worker and DB geographically close within supported regions. Use TLS, credentials scoped to environment, small connection pools and health-checked connections. Use pooled runtime URL and direct migration URL. Stage and production data are separate. | Run Alembic once per release, check schema head, test a backup restored to an isolated database, and bound reconnects on wake. [Neon pooling](https://neon.com/docs/connect/connection-pooling) · [Compute suspension](https://neon.com/docs/introduction/scale-to-zero) |
| Gemini | Configure the same verified model settings in backend processes that call AI. Set project usage alerts and application budgets. | One synthetic live embed/generate round trip plus quota-error and refusal handling in deterministic tests. |

**Hosting trade-off.** The reliable deployed MVP has two paid Render services. Local development runs the same API and worker in two terminals. Render documents idle spin-down on its free web tier and ephemeral local files across restarts. The design needs no persistent disk and keeps accepted jobs in Neon. A continually polling worker can keep Neon compute awake even with little user activity. Size the plan for that cost and back off polling when idle. Verify current quotas/prices in the owner's dashboards at Prompt 9. [Render free-tier behavior](https://render.com/docs/free) · [Render persistent disks](https://render.com/docs/disks)

**Release order.** Test one locked commit in CI against disposable PostgreSQL. Back up production and check restore access. Run a single backward-compatible Alembic upgrade using a release task and the direct credential. Deploy API and worker, confirm matching revision/profile, then deploy the frontend. Keep the preceding app build compatible until smoke checks pass. Roll back the app or profile pointer if needed. Destructive schema cleanup gets a later migration after backup verification. Configure job age, error rate, provider latency, token usage, storage, queue depth and worker-recovery alerts. Check a small end-to-end journey after each deploy. [Render deployment lifecycle](https://render.com/docs/deploys)

**Scaling trigger.** If the corpus exceeds the configured storage cap or cold index builds breach the measured search budget, first measure original bytes, vector memory and query latency. Move originals behind `FileStore` to object storage, then change the vector adapter when warranted. Migrate by copying and verifying checksums/counts, dual-reading during transition, and cutting over after validation. Add worker replicas only after validating lease races, shared budgets, DB connections and provider capacity.

## 13. Prompt-by-prompt development roadmap

**How to use a checkpoint.** Each prompt begins by reading this file and the latest entry in `docs/PROGRESS.md`. It identifies the files to create or change, implements one vertical slice, supplies complete updated files when appropriate, then stops for verification. Record the commands, actual results, remaining tasks, and a redacted error if blocked. Use “implemented, verification pending” when the owner has yet to run the check. If a stage fails, fix it and repeat that checkpoint before moving on.

**Responsibilities.** ChatGPT owns architecture, implementation, migration design, connected UI, tests, code review, debugging, optimization, deployment manifests and explanations. The owner creates accounts, installs software as guided, puts credentials in private settings, runs the supplied commands, tests the experience and performs account-specific deployment actions. ChatGPT should request only a redacted error or a screenshot when evidence is needed.

| Prompt and prerequisites | Objectives and modules | Expected output and acceptance checkpoint |
|---|---|---|
| **2 · Project foundation**. Needs the blueprint and a local Windows development environment. No cloud accounts needed to start. | Initialize `frontend/`, `backend/`, settings, independent `.env.example` files, `.gitignore`, React shell, FastAPI liveness, build/test tooling, locks, README, progress ledger and stage verification script. Verify supported Node/Python pair and native FAISS install path on Windows/Linux. | React opens and visibly reports the real API health result. `GET /health/live` returns 200. Typecheck, frontend build and backend smoke test pass without credentials. A missing API shows a real error and retry. |
| **3 · Database and backend core**. Needs 2, Neon development and isolated test database credentials, locally generated operator token. | Add `db/`, `models/`, `repositories/`, access dependency, error middleware, `migrations/`, workspace seed, collections, document metadata reads/management and job records. Introduce feature-specific tables via reviewed migrations when first used. Establish OpenAPI generation. | Upgrade a fresh test DB to head, verify constraints and pooled runtime connectivity. Test collection CRUD, document metadata against seeded fixtures, missing token, cross-workspace 404, pagination, consistent errors, and upload-independent DB readiness. |
| **4 · Document processing**. Needs 3 and three small redistributable fixtures. | Add file store, multipart intake, processor registry, `source_units`, chunks, events, worker leasing and checkpoints. Expose original, reader metadata, text, deletion preview and retry. Stage 4 ingestion finishes at `text_ready` and records a successful text-extraction job. | Upload one PDF, DOCX with a table and UTF-8 TXT. Verify physical page 2, headings/lines and Unicode offsets. Reject oversized/disguised input, mark scanned/encrypted files, distinguish empty/partial pages, and recover from a stopped worker. Repeat upload and verify deterministic duplicate handling. |
| **5 · Gemini, embeddings and RAG**. Needs 4, Gemini project/key entered privately, verified models, and a synthetic Q&A fixture. | Add `ai/`, `retrieval/`, `rag/`, model-check and embedding-backfill CLI, vector migration, evidence validation and budget accounting. Queue embedding jobs for existing `text_ready` documents. New uploads run text extraction then embedding as one logical ingestion. Expose internal services to tests before adding feature routes. | Run model capability probes. Existing documents reach `ready`. Restart and rebuild an index without re-embedding. Validate single-page retrieval, unknown answers, wrong-source quote rejection and a dimension mismatch. Record chosen model/profile and fixture scores. |
| **6 · Core AI features**. Needs 5 and two related test documents. | Add `search`, `conversations`, and `analysis` services/routes. Persist turns, scopes, citations, artifacts and items. Implement single/multi-chat, follow-ups, search across collections, whole-document summaries, insights, field extraction and comparisons. | Ask a follow-up, reload and open its cited passage. Search a collection. Compare two explicit conflicting figures and identify missing coverage. Include a fact on the last page in a broad summary fixture. Replay an accepted POST and verify one published result. |
| **7 · Advanced AI features**. Needs 6 and an evidence-bearing study fixture. | Add notes and anchors, decks, quizzes, grading, stored attempts, study summaries/important questions, saved-chat filters, rename/delete, deletion impact for all derived data and revision views. Extend shared artifact types and public serializers. | Create/edit/delete a note, generate and flip a deck, grade a quiz and revisit a missed answer with its citation. Check the ungraded response for answer leakage. Save/rename a conversation and verify persistence. Delete a document used by two chats and inspect cleanup. |
| **8 · Premium frontend**. Needs 7 and current OpenAPI types. | Build all routes in `frontend/src/features/`, design tokens, reader, source drawer, polling, upload queue, scope controls, conversation and study views. Wire every action to real APIs. Add frontend tests and Playwright journeys, including reload and failure recovery. | Complete the reference journey with a mouse and keyboard, at 375 px and 1440 px, and with reduced motion. Inspect a real original PDF page, jump to a TXT line, return focus, recover a failed job, see the real empty state and keep quiz answers hidden until submission. |
| **9 · Integration, optimization and deployment preparation**. Needs 8 and isolated staging accounts for hosted verification. | Run all suites, migration/restore rehearsal, retrieval evaluation, accessibility and contract checks. Profile latency/memory, fix regressions, produce `render.yaml`, Vercel routing, CI, secret inventory, rollback and step-by-step deployment instructions. | Clean clone builds, tests and migrates with locked dependencies. Staging supports a deep link, upload, restart mid-job, cold-index search, cited follow-up, grade and delete. Test CORS denial and secret-free build. Record restore result, metrics and deployment smoke evidence. Owner performs paid/account-specific deployment actions. |

### Windows commands and working directories

**Today (Prompt 1).** There is nothing to install or run. To locate this blueprint, open PowerShell and run the two lines below. The first line moves into the project. The second checks that the reference file exists and should print `True`.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI'
Test-Path -LiteralPath '.\docs\MASTER_BLUEPRINT.md'
```

**From Prompt 2 onward.** These are the planned commands for the named files once that prompt delivers them. Each prompt supplies installation commands for its pinned versions and names the output to expect. A terminal is a window for entering commands. A server command keeps running in that window until you press **Ctrl+C**. Open another PowerShell window for the next service.

| When / working directory | Command | What it does |
|---|---|---|
| Prompt 2, `backend` | `py -3 -m venv .venv` | Creates a project-local Python environment using the confirmed supported Python installation. If multiple Python versions are installed, Prompt 2 substitutes the exact verified launcher selector. |
| Prompt 2, `backend` | `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock` | Installs the locked backend and test dependencies into that environment. |
| Prompt 2, `frontend` | `npm ci` | Installs the frontend versions in `package-lock.json`. |
| Terminal A, `backend` | `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` | Starts the local API. Keep this terminal open. |
| Terminal B, `frontend` | `npm run dev -- --host 127.0.0.1 --port 5173` | Starts the web app. Open `http://127.0.0.1:5173` in a browser. |
| Separate terminal, any directory | `Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/live'` | Checks the API directly. Expect status `ok`. |
| Prompt 3+, `backend` | `.\.venv\Scripts\python.exe -m alembic upgrade head` | Applies reviewed migrations to the configured development database. Prompt 3 first verifies the target without printing credentials. |
| Prompt 3+, `backend` | `.\.venv\Scripts\python.exe -m alembic current` | Displays the applied migration. Compare it with the expected head. |
| Terminal C from Prompt 4, `backend` | `.\.venv\Scripts\python.exe -m app.worker` | Starts the background processor. Leave it open while using uploads and generation. |
| Prompt 5, `backend` | `.\.venv\Scripts\python.exe -m app.cli.check_models` | Uses the private backend settings for a small live generation and embedding probe. It reports model capability and dimensions without printing the key. |
| Prompt 5, `backend` | `.\.venv\Scripts\python.exe -m app.cli.backfill_embeddings` | Queues missing embeddings for existing extracted documents. Re-running skips work already queued or complete for the profile. |

To reach `backend`, run `Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\backend'`. For `frontend`, run `Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\frontend'`. To run a stage checkpoint, move back to the project directory using the first command in the Prompt 1 block.

The stage verifier is created in Prompt 2 and extended in each subsequent prompt. It exits unsuccessfully for a missing required service or skipped required test. It uses a separate test database, labelled fixtures, and synthetic provider doubles for repeatability. An opted-in live probe is reported separately. The commands below run from the **project directory** at the end of their respective stages.

| Stage | Exact checkpoint command | What a passing result covers |
|---|---|---|
| 2 | `.\scripts\verify.ps1 -Stage 2` | Dependency imports, API smoke, typecheck and production web build. |
| 3 | `.\scripts\verify.ps1 -Stage 3` | Migrations, authorization, metadata CRUD and generated API types. |
| 4 | `.\scripts\verify.ps1 -Stage 4` | File limits, all three parsers, locators, job recovery and deletion. |
| 5 | `.\scripts\verify.ps1 -Stage 5` | Embeddings, cache rebuild, grounded/unknown answers and retrieval fixture scores. Run the model probe above for live account evidence. |
| 6 | `.\scripts\verify.ps1 -Stage 6` | Search, conversation continuity, citations, summary coverage, extraction and comparison. |
| 7 | `.\scripts\verify.ps1 -Stage 7` | Notes, study generation, grading, saved conversations and dependent deletion. |
| 8 | `.\scripts\verify.ps1 -Stage 8` | Browser journeys, mobile layout, keyboard navigation, loading/error screens and contract drift. |
| 9 | `.\scripts\verify.ps1 -Stage 9` | Cumulative local/CI release checks. The deployment runbook separately records actual restore, hosting and live smoke outcomes. |

At every stage, report expected versus observed results. A manual deployment or browser check is pending until the owner confirms it. If an architecture change becomes necessary, document the reason, affected contracts/data, migration, verification and rollback *before* making the change. Carry unresolved issues into the progress ledger.

## 14. Risks and prevention

| Risk and symptom | Prevention and evidence required |
|---|---|
| Files or FAISS disappear on deploy | Store originals, vectors and text in Neon and recreate indexes from stable IDs. Restart both services and verify the original digest, search results and citations with zero re-embedding calls. |
| A worker repeats a job or revives deleted data | Leased jobs, fenced writes, durable checkpoints, revalidated targets and idempotency keys. Test a crash after provider response and before commit, concurrent turns and deletion during processing. |
| References point to the wrong text | Immutable units and spans, code-point conversion, one-based PDF pages, structured DOCX/TXT locators. Test emoji, combining characters, tables, a cover page and near-duplicate paragraphs. |
| Scans, complex PDF layout or ignored document elements distort a result | Flag extraction gaps and counts. Show original beside text. Include multicolumn, mixed scans, headers and tables in acceptance fixtures. Prefer a partial result to invented coverage. |
| Semantic similarity retrieves a plausible but wrong passage | Evaluate scope filtering, top-k, overlaps, missing evidence and query rewrite with a labelled fixture set. Calibrate per model and review failure cases after any profile change. |
| Summary misses a late section or comparison invents a contradiction | Map all readable units, aggregate linked evidence, report coverage and test an end-of-file fact. Test differences in units, dates, populations and a silent source. |
| Grounded-looking answer cites an unrelated quote | Validate labels and exact spans, test claim meaning separately, and abstain on failed support checks. Maintain fixtures for negation, changed numbers, absent answers and instructions embedded in a source. |
| Unexpected bills, quotas or sleeping hosts | Bound jobs, batches, tokens and daily usage. Measure polling costs. Show retry/wake states. Use local development until ready for paid hosting. |
| Confidential content leaks across requests, logs or previews | Restrict data by workspace for all reads including blobs, clear client caches on lock, redact logs, restrict origins and separate environments. Test a second workspace and review production build assets. |
| Changes to AI models or native packages break deploys | Pin versions, verify native imports on target platforms, probe model capability with the owner's project and retain the previous index profile until rollback expiry. |
| Database capacity or restore time grows unexpectedly | Track bytes and chunk counts, reserve headroom for migrations, keep large fields out of listings, alert before caps and rehearse restoring to a separate DB. |
| PDF parser licensing or provider terms affect distribution | Review PyMuPDF's AGPL/commercial terms and the selected Gemini service terms before releasing the product to others. Record the chosen licensing path and account/tier constraints in the release runbook. [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright) · [Gemini terms](https://ai.google.dev/gemini-api/terms) |

**Prompt 9 quality gates.** Build a versioned evaluation set with at least 30 labelled questions covering the three formats, single and multi-document scopes, known answers, absent answers and conflicting claims. On the answerable subset, target at least 90% retrieval hit@5 (the expected evidence appears in the first five results). Require every returned citation to resolve to an in-scope verbatim excerpt, every labelled unanswerable fixture to abstain, and both sources to be cited in supported change/contradiction fixtures. Manually review claim support and record counts and misses alongside the aggregate score. Run the same fixtures after changing the model, chunker or ranker.

Measure p50/p95 for search, enqueue, generation and index rebuilding on a documented staging corpus. Initial targets are p95 under 1 second for job acceptance after the upload finishes and under 3 seconds for warm search on the capped workspace. Report cold and provider latency separately. Test the maximum-size file and workspace memory ceiling. Record measured results, environment and deviations before release.

## 15. Final architecture decisions

1. Deliver the specified React/Vite/TypeScript/Tailwind/Framer Motion and FastAPI/PostgreSQL/Gemini/FAISS stack in nine gated prompts.
2. Start with one private, operator-protected workspace. Introduce individual identities through the workspace resolver when multi-user ownership is needed.
3. Keep a modular Python backend with a separate worker and a PostgreSQL queue. Persist inputs and job creation in one transaction.
4. Keep original bytes, canonical source units, immutable chunk spans and versioned float32 embeddings in Neon. Enforce explicit capacity limits.
5. Use exact per-document FAISS inner-product indexes over normalized vectors. Rebuild caches from Neon and filter scope before searching.
6. Bind every factual AI claim to validated evidence. Preserve real locators, report partial coverage and abstain when evidence is missing.
7. Use scope-aware retrieval for questions and full-coverage windowed processing for broad analysis, with source-preserving synthesis.
8. Pin model IDs centrally after capability checks. Version prompts, embedding profiles and text revisions independently.
9. Use versioned REST, Pydantic/OpenAPI contracts and generated TypeScript types. Use durable jobs with polling for long operations.
10. Keep mixed-source history honest with immutable conversation scopes, explicit deletion impact and transactional removal of dependent outputs.
11. Deploy static UI on Vercel, a paid Render web process and worker, Neon persistence and backend-only Gemini access. Verify migrations, restore and restart recovery before release.
12. Track implementation and observed verification separately. Record reasons and migration impact before revising an architecture decision.

## 16. Project checklist

Mark a box only after its stated evidence exists. This blueprint is the initial record. Prompt 2 creates `docs/PROGRESS.md` with stage, date, changed files, commands, expected/actual results, outstanding work and the next checkpoint.

- [x] **Prompt 1 — Master blueprint.** Product scope, stack, diagrams, schema, API, RAG, UI, security, deployment, roadmap and verification criteria specified.
- [x] **Prompt 2 — Foundation.** Pinned runtimes/dependencies, established folders, env templates, ignore rules and progress ledger. Verified real API health, web shell, tests and build.
- [ ] **Prompt 3 — Data and access.** Database models, migration, metadata, conversation and message routes are implemented and locally tested. Neon setup and live readiness remain pending. Authentication and collections were deferred by the Prompt 3 scope and require a revised schedule before public hosting.
- [ ] **Prompt 4 — Ingestion.** Validate and persist all formats, extract and locate text, chunk, track jobs/history, retry failures, view originals and verify deletion and crash recovery.
- [ ] **Prompt 5 — AI foundation.** Store Gemini settings privately, verify model capabilities, embed/backfill documents, build/rebuild FAISS, calibrate retrieval, check citations and test abstentions.
- [ ] **Prompt 6 — Core intelligence.** Verify one/many-document conversations, follow-ups, semantic search, all summary styles, insights, structured extraction, comparisons and coverage reporting.
- [ ] **Prompt 7 — Study and persistence.** Verify notes, flashcards, questions, quiz grading/explanations, missed-item review, saved chat management and deletion of dependent data.
- [ ] **Prompt 8 — Product UI.** Connect every screen and action. Verify uploads, reading, source navigation, search, chat, compare, study, keyboard/mobile/reduced-motion behavior, and recovery states.
- [ ] **Prompt 9 — Integration.** Run cumulative tests, contract checks, quality evaluations, resource benchmarks, security checks and migration/backup/restore rehearsal.
- [ ] **Prompt 9 — Deployment readiness.** Verify configuration, service sizing, region, credentials, provider terms, costs, alerts and rollback instructions with the owner.
- [ ] **Hosted acceptance.** Owner performs account-specific deployment. Verify the two-document reference journey, durable restarts, source cleanup and permission boundaries on the deployed services. Record the verified URL and release revision privately.

**Current checkpoint (28 November 2026).** Prompts 1–4 have been implemented and verified for their actual prompt scopes. Prompt 4's later instruction chose local private file storage and text extraction; chunking, durable jobs, retry processing and hosted storage remain outstanding from the broader blueprint. This scope change and migration impact are recorded in the [progress record](PROGRESS.md). Prompt 5 now implements passage chunking, embedding, search and cited answers. The live Google account check and corpus-specific relevance calibration remain open. See [intelligence setup](INTELLIGENCE.md). Prompt 6 is next.
