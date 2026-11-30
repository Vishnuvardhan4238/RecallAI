# Intelligence dashboard

Open Intelligence in the workspace sidebar. Select a project to limit evidence to that project's documents, user messages, active memories and recorded relationships. Workspace analysis groups repeated topics within each project. The Explorer tab uses the Memory Center graph.

## Using the Knowledge Explorer

Open **Explorer**, then enter a concept or choose **Browse starting points**. Selecting a result shows the focus node and up to four directly connected nodes. Select a neighbor to follow it, or choose **Previous focus** to go back. **Expand connections** shows up to eight neighbors per page. Select a relationship to inspect its direction and evidence. A document or passage detail links to the original source through the library.

**Full graph** groups connected nodes together and displays nine per page. Search locates a node across pages. Use the node-type filter to narrow the view. Drag empty canvas space to pan on a desktop or scroll by touch on mobile. The controls below the canvas let you zoom, fit the graph or reset the view. Topology loads on the first exploration action and indexed passage text loads when selected.

## How suggestions work

The API reads at most 120 recent active memories, 60 completed documents, start, middle and end samples from long documents, up to 40 indexed passages (including PDF pages), 80 recent user messages, 30 projects and 150 memory relationships. It examines bounded excerpts rather than reading every page. A shared concept or substantive phrase can suggest a comparison. Domain vocabulary groups recognized aliases and related neural architectures. Stopwords, common upload instructions and repeated generic headings are filtered. Stored dependencies and the ordered study maps identify prerequisites. A gap describes the coverage of the sampled records. Dates describe when material was saved, not the user's proficiency. Search queries are not logged for this feature.

Ranking uses distinct source identities, source types, topic specificity, timestamps and project scope. Recorded dependencies, open issues and pinned memories also contribute recommendations. Matching explicit study preferences can promote review or comparison suggestions. The dashboard shows a short list, with evidence excerpts, source links and recorded or inferred labels. Disabling memory retrieval in Memory settings excludes memory evidence from new analyses. Saved learning paths are independent study records with their own copies of the selected passages and checkpoints. Delete a saved path to remove those copies.

Source edits invalidate cached cards within the same database transaction. Opening the dashboard compares a fingerprint of the scoped evidence and the UTC day. If stale and enabled, a FastAPI background task regenerates one batch. The UI polls briefly for completion. Refresh works manually when proactive analysis is off. PostgreSQL workspace locking serializes refreshes and settings changes. Dismiss removes the card and retains its identifier to suppress that suggestion across refreshes. No always-on worker, notification service or Gemini calls are needed.

## Learning and review

Request a curriculum for reinforcement learning, machine learning or software architecture. Each has ordered concepts, objectives, prerequisites, exercises and completion criteria. Matching saved references attach to individual topics. Open Gaps to inspect sampled coverage by domain. Other goals use up to six evidence-backed steps and saved prerequisite links. Open Edit checkpoint to modify a step and add up to five HTTP or HTTPS resource links. Start a path, mark steps complete, rename it or delete it. Review chooses due active memories with pinned and important items first. Difficult schedules tomorrow. Understood uses the configurable interval, halved for important items when personalization is enabled. Later uses the selected snooze interval. Remove takes that memory out of the queue. The current schedule includes older reminders. Review history shows actual decisions recorded since migration 0007, with their interval and resulting date. Earlier outcomes cannot be reconstructed from the original due date.

## API and storage

Under `/api/v1/intelligence` use GET dashboard, POST refresh, GET insights, DELETE insights/{id}, PUT settings, GET/POST learning-paths, PATCH/DELETE learning-paths/{id}, and POST review. The dashboard supplies ranked recommendations, gap cards, review items and recent saved paths. Dashboard, refresh, insights and path lists accept project_id. Insight and path lists support offset and limit. Swagger provides the request bodies.

The comparison endpoint is GET `/intelligence/insights/{id}/comparison`. GET `/intelligence/coverage` accepts a domain and optional project. GET `/intelligence/review-schedule` and GET `/intelligence/review-history` accept project, offset and limit. Use the query parameter `project_id` for project scope.

Migration `0007_review_events` adds review history and its per-memory date index. Migration `0006_proactive` adds intelligence_controls, insight_batches, learning_paths and knowledge_reviews. Use `.\.venv\Scripts\python.exe -m alembic current` from the backend folder to inspect the installed revision.

From the project root, run the release check in PowerShell. It checks Python dependencies, runs the isolated backend tests, builds the frontend and exercises the production build in Chrome using temporary SQLite records and private loopback ports.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 9
```

## Retrieval preview and project assignments

In AI Chat, select a project and documents, enter a question, check **Preview retrieval only** and click **Inspect retrieval**. The read-only POST `/chat/retrieval-preview` endpoint uses the shared memory selector, stored chunk offsets, conversation scope and prompt assembly. It shows ranked evidence, lexical matches, scope, context and an approximate token count. It examines up to 1,500 indexed passages; semantic chat may rank passages differently. Preview requires no Gemini key or quota and creates no chat messages.

In Memory, use **Edit** to change content, category or project. Choose **Unassigned** to detach a memory. Source history and confidence survive reassignment. Memory and candidate lists are paginated. Select a project to associate existing memories or assign several documents in one transaction. Document details also support reassignment. Explorer draws recorded lineage, structured fact mentions, explicit relationships, indexed passages, saved paths and cached insight evidence. Select a node or edge to inspect its details.

Open **Compare references** on a theme to inspect that insight's sources, shared topics, unique passages and recorded relationship evidence. Coverage and comparison use bounded excerpts. An unmentioned topic or an absent contradiction link leaves the question open.

To exclude additional workspace vocabulary, set a comma-separated environment value in the PowerShell window that starts the backend, then start the API. For example:

```powershell
$env:INSIGHT_EXTRA_STOPWORDS = 'fixture,placeholder'
```

## Try it in the app

1. In Memory, save a fact and pin it. In Intelligence, select the same knowledge space and refresh. Open Supporting sources on the review suggestion.
2. Under Learning paths, enter a topic from the memory. Create and start the path. Edit a checkpoint, mark it complete and reload to check the saved progress.
3. Under Review, choose Difficult or Later. The memory leaves the due queue until the scheduled date.
4. In Settings, disable automatic refresh. After another source edit, use Refresh insights to regenerate suggestions explicitly.

