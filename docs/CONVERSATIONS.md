# Conversations and document analysis

Open [AI Chat](http://127.0.0.1:5173/chats), choose one or more indexed documents and send a question. A successful first turn names the conversation. Select its title in the history sidebar to reopen it. Use the source selector to change scope. The assistant uses earlier turns with the same selection. Choose **General knowledge** explicitly for an answer outside your documents.

**Summarize** requires one indexed document. Choose quick, detailed, section-by-section, key takeaways, concepts, action items or executive summary. **Compare documents** accepts two or more indexed documents or the entire indexed library. Expand a numbered citation to see the supporting quote, inspect its original chunk or open the uploaded file. PDF links carry the page number when available. Browsers download the original TXT or DOCX file.

## Backend contracts

All paths have the existing `/api/v1` prefix. The existing conversation CRUD and message history endpoints remain available. Creating a conversation now accepts an empty JSON object.

| Operation | Behavior |
|---|---|
| POST /conversations/{id}/turns | Accepts a question, task, source selection, request UUID and previous message ID. Returns the saved assistant message. Regeneration replaces the latest answer only after the replacement succeeds. |
| DELETE /conversations/{id}/messages | Clears the selected conversation while retaining its title. |
| GET /documents/{id}/original | Serves a workspace-owned uploaded file through the backend. |

Turn modes are `question`, `summary`, `compare` and `general`. Search and standalone question answering still use `/search` and `/ask`. Source references identify the document and chunk. A stale conversation head returns HTTP 409. The user and assistant messages commit together. Retry uses the original request UUID. A provider failure leaves existing history intact.

## Context and evidence

The backend examines at most 64 recent messages in one conversation. It selects up to six recent compatible messages and two older keyword matches, bounded to 1,600 characters per message. Gemini resolves references into a standalone retrieval query. Retrieved passages supply evidence for the final answer. Multi-document ranking gives distinct documents representation among eligible hits. Summaries and comparisons process consecutive groups of at most ten passages and reduce verified excerpts into the final context.

Each factual finding must reference an exact quote in the supplied evidence. The backend labels inferences and general knowledge. Exact quote validation checks traceability. It cannot establish that every interpretation is correct. Long-document reductions are lossy and can require many provider calls. Very large analyses can outlast the UI request timeout. Answers are displayed once citation validation finishes. Streaming and a durable analysis queue are outside this implementation.

## Files

New backend modules are `app/schemas/chat.py`, `app/ai/conversation.py`, `app/services/analysis.py`, `app/services/dialogue.py` and `app/api/routes/dialogue.py`. New tests are `tests/test_dialogue.py` and `tests/test_live_dialogue.py`. Modified backend modules are `app/api/router.py`, `app/schemas/records.py` and `app/services/intelligence.py`. Existing conversation and message tables store turns, citations and scope. There is no new migration.

New frontend files are `src/api/dialogue.ts`, `src/components/chat/ChatMessage.tsx`, `src/pages/ChatPage.tsx`, `src/styles/chat.css` and `tests/chat.mjs`. Updated files include the frontend router, package manifest and lockfile, stage verifier, intelligence guide and progress record.

## Verification commands

In PowerShell run the cumulative verifier from the project root.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 6
```

With Vite running, use the installed Chrome browser for the UI regression. The test supplies its own conversations and documents.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\frontend'
npm.cmd run test:chat
```

To run the optional live account test, use the following in PowerShell. It sends two synthetic documents to Google, consumes quota and uses a temporary database and temporary local files.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\backend'
$env:RECALLAI_LIVE_GEMINI = '1'
.\.venv\Scripts\python.exe -m pytest -q tests/test_live_dialogue.py
Remove-Item Env:RECALLAI_LIVE_GEMINI
```
