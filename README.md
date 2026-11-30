# RecallAI

### 🚀 [LIVE DEMO](https://recall-ai-lac.vercel.app)

[Prompt 5 setup, model settings, retrieval APIs and Windows commands](docs/INTELLIGENCE.md)

RecallAI is a document intelligence workspace for reading, searching, and studying uploaded material. The dashboard shows API connectivity. My Documents accepts PDF, DOCX and TXT uploads. Search and AI Chat use indexed documents and show source passages.

## A — Initial setup requirements

Install **64-bit Python 3.12**, **Node.js 22 or 24 LTS with npm**, and **Visual Studio Code**. Enable the Python launcher during Windows installation. Open **PowerShell** from the Windows Start menu and run these commands one line at a time.

```powershell
py -3.12-64 --version
node --version
npm.cmd --version
code --version
```

Expect `Python 3.12.x`, `v22.x.x` or `v24.x.x`, an npm version, and a VS Code version. The `.cmd` suffix selects the Windows npm launcher when PowerShell script execution is restricted. Using a supported Node/Python pair keeps the lockfiles and later native dependencies reproducible.

## B — Project creation and dependencies

The files are already in `C:\Users\eagle\Downloads\RecallAI`. For a fresh copy on another computer, create a `RecallAI` folder under Downloads first, then copy the full project into it. Run the following in PowerShell. VS Code opens with the project's folders in its Explorer. If `code` is unavailable, use **File → Open Folder** in VS Code and select RecallAI.

```powershell
$project = Join-Path $env:USERPROFILE 'Downloads\RecallAI'
New-Item -ItemType Directory -Path $project -Force | Out-Null
Set-Location -LiteralPath $project
code .
```

In VS Code, choose **Terminal → New Terminal** and select PowerShell. In that window, create the backend's virtual environment and install the pinned development packages.

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI\backend"
py -3.12-64 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.lock
```

A virtual environment gives this project its own Python packages. Successful activation adds `(.venv)` to the terminal prompt. If Windows blocks activation, run the command below while still in the `backend` folder. The remaining instructions use the virtual environment’s Python directly and work either way.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
```

Use the terminal's **+** button for a second PowerShell terminal. Install the frontend dependencies there.

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI\frontend"
npm.cmd ci
```

Successful installation exits without an error and creates `frontend\node_modules`. Python packages go into `backend\.venv`. Both directories are local to this computer.

## C — Project structure

```text
RecallAI/
├── frontend/
│   ├── src/
│   │   ├── api/             Fetch client and typed health service
│   │   ├── app/             Runtime configuration, routes and motion preferences
│   │   ├── components/      Sidebar, shell and API status
│   │   ├── pages/           Dashboard, feature previews and unknown routes
│   │   └── styles/          Tailwind and shared visual tokens
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/             API router and versioned health endpoint
│   │   ├── core/            Settings, request context, errors and logs
│   │   └── schemas/         Shared response models
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── requirements-dev.lock
├── docs/                   Master blueprint and progress record
├── scripts/verify.ps1      Stage checkpoint
├── .gitignore
├── DEVELOPMENT.md
└── README.md
```

## D — Files and stack

The frontend and backend source files are already created. Open a file from the [complete source inventory](DEVELOPMENT.md#prompt-2-file-inventory) to see its path, role, and full contents. `npm ci` and `pip install` install dependencies for those files. They do not scaffold a new application.

React renders the UI. React Router connects the pages. TypeScript checks contracts, Vite serves and bundles the app, Tailwind supplies utility styles, Motion for React supplies restrained transitions, and Lucide supplies icons. Fontsource bundles locally served DM Sans and Spectral. The HTTP client uses the browser's Fetch API.

FastAPI exposes REST routes and Swagger, Uvicorn serves the API, and Pydantic validates responses and settings. Python dotenv reads local settings. pytest and Starlette's HTTPX2 test transport exercise the app in-process, including startup and CORS.

## E — Environment setup

From PowerShell, copy the sample settings if a local file does not already exist.

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI"
if (!(Test-Path -LiteralPath '.\backend\.env')) {
    Copy-Item -LiteralPath '.\backend\.env.example' -Destination '.\backend\.env'
}
if (!(Test-Path -LiteralPath '.\frontend\.env.local')) {
    Copy-Item -LiteralPath '.\frontend\.env.example' -Destination '.\frontend\.env.local'
}
```

Keep `VITE_API_BASE_URL=http://127.0.0.1:8000` in `frontend\.env.local`. The client appends `/api/v1`. In `backend\.env`, keep `APP_ENV=development`, `BACKEND_HOST=127.0.0.1`, `BACKEND_PORT=8000` and `API_PREFIX=/api/v1`. `APP_NAME` and `APP_VERSION` appear in the API metadata. `DEBUG` controls the development log level. `CORS_ALLOWED_ORIGINS` is a JSON list of exact UI origins, with no trailing slashes. Keep both provided local origins. If you change the API port, update the frontend setting and restart both servers. Keep the API prefix at its documented default unless you update the client contract too.

These values also have local defaults. Prompt 2 needs no external accounts, API keys or database credentials. Future backend credentials go in the ignored `backend\.env` or the hosting secret store. Vite variables are public. Use only the public API URL in the frontend environment.

## F — Run the application

**Terminal A · Backend**

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI\backend"
.\.venv\Scripts\python.exe -m app
```

Expect `API started environment=development` and `Uvicorn running on http://127.0.0.1:8000`. Leave it open. Restart after backend code or settings changes; the default launcher does not reload automatically. Add `--reload` only if you want automatic Python restarts and your terminal environment supports process spawning.

**Terminal B · Frontend**

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI\frontend"
npm.cmd run dev
```

Expect a Vite `Local` URL. Leave both terminals open and use your browser.

| Location | What you should see |
|---|---|
| [RecallAI dashboard](http://127.0.0.1:5173/) | Welcome screen, sidebar, and **API connected** with a version on wider layouts. |
| [FastAPI Swagger](http://127.0.0.1:8000/docs) | RecallAI API and the **GET /api/v1/health/live** operation. |
| [API liveness JSON](http://127.0.0.1:8000/api/v1/health/live) | Status `ok`, application `RecallAI`, and version `0.1.0`. This reports the API process. |

Press **Ctrl+C** in each terminal when you are finished.

## G — Testing

Open a third terminal and run the automated checkpoint. This runs Python dependency checks, backend tests, frontend type-checking, and a production frontend build. It uses the installed dependencies and does not need both servers to be running.

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Downloads\RecallAI"
.\scripts\verify.ps1 -Stage 2
```

If PowerShell blocks the script, use the one-process invocation below. It avoids changing your permanent policy settings.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Stage 2
```

To check the running API directly from any terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/live'
```

Manual checklist with both servers running:

1. Open the dashboard. Confirm the API shows **API connected**, upload is disabled with availability text, and Recent documents is empty.
2. Click My Documents, AI Chat, Search and Study Tools. Check the address changes and each screen explains its availability. Use Back to dashboard and reload a destination directly.
3. Open the browser's device toolbar and check a width of 375 px. Open the navigation dialog, choose a page, and verify it closes. Test Tab and Escape using the keyboard. Check that the page fits without sideways scrolling.
4. In Swagger, expand liveness and click **Try it out → Execute**. Confirm HTTP 200 and status `ok`.
5. Stop the backend only. Reload the web app and confirm **API unavailable** and a retry button. Restart the backend and click **Retry API connection**. It should show **API connected** again.

## H — Troubleshooting

| What you see | What to do |
|---|---|
| Python, npm or VS Code command is missing | Close and reopen PowerShell after installation, then repeat section A. Use **Open Folder** if only the VS Code command is missing. |
| Python launcher cannot find 3.12 | Run `py -0p` to list installations and install the 64-bit Python 3.12 build if it is missing. |
| PowerShell blocks activation or npm | Invoke `.\.venv\Scripts\python.exe` directly and use `npm.cmd`. For the checkpoint use the command in section G. |
| Backend is offline in the browser | Run the liveness command. If it fails, inspect Terminal A and confirm the port. If it passes, compare the browser origin with `CORS_ALLOWED_ORIGINS` and check `VITE_API_BASE_URL`. Restart servers after edits. |
| Port 8000 or 5173 is already in use | Close the other server if it is yours. The default frontend intentionally fails on a busy port so the origin remains consistent. |
| Dependency install fails | Check the first error and verify you are in the right folder and on the versions in section A. npm requires access to its registry and pip requires access to PyPI. |
| Reload reports a Windows process error | Start with the default `python -m app` in Terminal A, using the virtual environment's Python. Restart by hand after backend code changes. |

## I — Development checkpoint

See the [progress record](docs/PROGRESS.md) for observed test evidence. The responsive shell and API connectivity remain available.

## Prompt 3 database foundation

The backend includes PostgreSQL models, Alembic migrations, metadata routes, saved conversations and saved messages. Follow [database setup](docs/DATABASE_SETUP.md) to configure Neon privately and check database readiness. Run `\.\scripts\verify.ps1 -Stage 3` from the project root for isolated database-core checks.

## Prompt 4 document upload and processing

RecallAI now accepts PDF, DOCX and TXT files up to 10 MiB. Set `MAX_UPLOAD_BYTES` in the private backend environment file to adjust the limit. Originals are stored under `backend/uploads` by default, outside the frontend. Set `UPLOAD_DIR` to a private absolute directory when needed and include it in your backups.

Open `http://127.0.0.1:5173/library` to upload by drag and drop or file picker. The page shows upload progress, processing results, errors, saved documents and deletion. Processing completes during the upload request. Scanned PDFs are marked `failed` with error code `ocr_required`. TXT supports UTF-8, UTF-8 BOM and Windows-1252.

The new routes are `POST /api/v1/documents/upload` with one multipart `file` and `GET /api/v1/documents/{document_id}/content` for extracted text and PDF pages. Existing list, detail and delete routes now report processing results and remove local originals.

The additive `0002_document_content` migration was applied to the configured Neon database. To verify it from the backend folder, run:

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\backend'
.\.venv\Scripts\python.exe -m alembic current
```

Run `.\scripts\verify.ps1 -Stage 4` from the project root for isolated tests and a frontend build. Start the backend with `.\.venv\Scripts\python.exe -m app` from `backend`, and start the frontend with `npm.cmd run dev` from `frontend`.

## Prompt 7 memory completion

The [memory guide](docs/MEMORY.md) covers projects, memory history and conflict review, the relationship graph, project-aware chat, and unified search.

## Prompt 8 intelligence

Open Intelligence in the sidebar for sourced suggestions, learning paths, project insights and scheduled memory reviews. Review history uses migration `0007_review_events`. The [Intelligence guide](docs/PROACTIVE.md) includes the Windows verification command, API routes and a short walkthrough.

## Prompt 9 local demo

With both servers running, open [Intelligence](http://127.0.0.1:5173/intelligence), choose **Explorer**, then **Browse starting points**. Select a connected node, inspect its evidence and use **Previous focus** to return. **Full graph** shows the wider workspace. See the [progress record](docs/PROGRESS.md) for the verified demo scope.
