# RecallAI document intelligence

## Configure Gemini locally

1. Open [Google AI Studio API keys](https://aistudio.google.com/apikey), choose your Google project and create an API key. Use a project with access to the selected embedding and generation models.
2. In PowerShell open the existing private settings file with `notepad "C:\Users\eagle\Downloads\RecallAI\backend\.env"`. Add a line beginning with `GEMINI_API_KEY=` followed by your key. Save it locally. Keep the database settings and keep the key out of frontend configuration, screenshots and chat.
3. Restart the backend after settings changes. The key enables automatic transmission of newly extracted passages to Google for embeddings. Search sends query text. Asking a question also sends the retrieved passages to Gemini. Provider quotas and charges follow your Google project.
4. Open My Documents. Click **Process / retry** for an existing extracted document. New uploads start indexing automatically when configured. Once the search index reads **ready**, open Search or AI Chat and choose a source or the full indexed library.

## Windows commands

From the backend folder, these commands install the locked dependencies, apply outstanding migrations, display the current revision and start the API. On this workspace installation and migration have already been performed. Stop the previous backend before starting another on port 8000.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\backend'
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m app
```

In a separate PowerShell terminal start Vite. Open [RecallAI](http://127.0.0.1:5173/library).

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\frontend'
npm.cmd run dev
```

## Settings and persistence

| Backend setting | Default | Meaning |
|---|---|---|
| GEMINI_API_KEY | unset | Private credential. Extraction works without one. |
| GENERATION_MODEL | gemini-3.5-flash | Structured answer generation. |
| EMBEDDING_MODEL | gemini-embedding-2 | Text embedding with retrieval instructions and a separate Content object per passage. |
| EMBEDDING_DIM | 768 | Length of each normalized float32 vector. Select a dimension supported by the configured model. |
| CHUNK_SIZE / CHUNK_OVERLAP | 1600 / 240 | Unicode characters. Each window stays within a PDF page. Prefer sentence breaks, then whitespace, then a hard cut. |
| RETRIEVAL_COUNT / MIN_SIMILARITY | 5 / 0.4 | Maximum returned passages and minimum cosine similarity. The threshold is an initial setting and needs evaluation on your corpus. |
| INDEX_DIR | backend/indexes | Private directory for derived FAISS files. |

Model defaults follow Google's [embedding guide](https://ai.google.dev/gemini-api/docs/embeddings) and [model catalog](https://ai.google.dev/gemini-api/docs/models). A replacement model must support the same SDK operation and input format. A change of embedding model, dimension or chunk settings requires processing the document again. The library reports **needs reindex**. Changing the answer model leaves embeddings valid.

Migration `0003_intelligence` adds indexing state, profile, digest and safe error details to documents, plus a chunk table keyed by UUID with a unique document/position pair. Each chunk points to an exact character range in extracted text or the corresponding PDF page. The filename comes from the parent document. SQL stores the normalized vectors as compact float32 bytes. A nullable vector marks an unfinished chunk. Chunk rows cascade on document deletion. Original files and extracted content keep their Prompt 4 storage.

## Processing and retrieval

Extraction completion starts a task with its own database session. Processing records chunking, embedding, indexing and ready states. Calls embed up to 16 chunks at once and commit each completed batch. Same-profile retries resume unfinished batches. Failures preserve extraction and expose a safe message. The library can restart interrupted jobs. Run one backend process for local development. In-process scheduling and locks do not coordinate multiple workers or survive shutdown as a durable queue.

Each document has one exact inner-product FAISS index in chunk order. A temporary file and atomic replacement publish it. Retrieval checks the database digest before deserializing. A missing or altered file is reconstructed from committed vectors. Scope and profile are checked before ranking. Scores from eligible indexes are merged into a global top-k. Only ready documents with matching profiles participate. This scan is intended for a local library.

The ask route sends numbered passages and requires structured claims with exact supporting quotes. The backend rejects out-of-range labels and quotes absent from the cited passage. Empty retrieval skips generation. These checks establish traceability. They cannot guarantee that every generated statement follows logically from its quotation. The standalone ask endpoint accepts independent questions. AI Chat now supports persisted follow-ups, summaries and comparisons. See the [conversation guide](CONVERSATIONS.md).

## API

Paths below use the existing `/api/v1` prefix. See [Swagger](http://127.0.0.1:8000/docs) for schemas.

| Method and path | Behavior |
|---|---|
| POST /documents/{id}/process | Schedule indexing or resume previously saved work. Returns 202. |
| GET /documents/{id}/intelligence | Stage, safe error, total and embedded chunk counts. |
| GET /documents/{id}/chunks?offset=0&limit=25 | Ordered source excerpts, chunk IDs, filename and page when available. |
| POST /search | Ranked source objects with similarity scores. |
| POST /ask | Answer text with numbered references and ordered source objects. |

Both query routes take a JSON body such as `{"query":"What did the report conclude?"}`. Supply `document_ids` as a nonempty list of document UUIDs to narrow scope. Queries accept up to 2,000 characters. Missing documents return 404 and invalid inputs 422. Gemini calls use a 25-second request timeout and up to two attempts on transient HTTP errors. A quota error during retrieval or generation returns 429. When a background embedding call fails, inspect the document status before retrying.

## Verify

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 5
```

Tests use SQLite, temporary indexes, native FAISS and mocked SDK responses. For a live account check, upload a short TXT file with a distinctive sentence. Wait for **ready**, ask about that sentence, and compare its citation with your original. Then ask a question the file cannot answer.
