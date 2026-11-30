# Database setup for RecallAI

A database stores the records RecallAI needs across restarts. PostgreSQL is the database software. Neon hosts PostgreSQL so you can connect to it over the internet. A connection string is the private address, username and password used by the backend. The browser only calls FastAPI.

## Create the Neon database

1. Open [Neon](https://neon.tech/) in your browser and sign up or log in.
2. In the Neon console, create a project named **RecallAI**. Select a region close to where you will run the backend. For local development, choose a nearby region.
3. Keep the project’s default database, or name it `recallai`. In the project’s **Connect** panel, select the database and role, then copy the **pooled** connection string for `DATABASE_URL`. Select the **direct** connection option and copy it for `MIGRATION_DATABASE_URL`. The pooled hostname generally contains `-pooler`. Neon documents the direct connection for schema migrations. [Neon connection guide](https://neon.com/docs/connect/connection-pooling)
4. Keep both strings private. Never paste them into ChatGPT, a screenshot, frontend code, or a tracked file.

## Configure the backend

Open `C:\Users\eagle\Downloads\RecallAI\backend` in VS Code. Copy `.env.example` to `.env` if it is absent. Edit only the two private values below. Use the exact strings from Neon and replace a `postgresql://` prefix with `postgresql+psycopg://`. Preserve any SSL query parameters. Percent-encode special characters in a password if you construct a URL yourself.

```dotenv
DATABASE_URL=postgresql+psycopg://USERNAME:PASSWORD@POOLED_HOST/DATABASE?sslmode=require
MIGRATION_DATABASE_URL=postgresql+psycopg://USERNAME:PASSWORD@DIRECT_HOST/DATABASE?sslmode=require
```

PowerShell command to copy the template, run from the project root:

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI'
if (!(Test-Path '.\backend\.env')) { Copy-Item '.\backend\.env.example' '.\backend\.env' }
code .\backend\.env
```

The project’s `.gitignore` excludes the private file. The frontend `.env.local` contains only the public API address.

## Apply and inspect the schema

A **model** is the Python description of a table. A **migration** is the reviewed instruction for changing that table. The **database** stores the actual tables and rows. Run these commands in a fresh PowerShell terminal in the backend folder.

```powershell
Set-Location -LiteralPath 'C:\Users\eagle\Downloads\RecallAI\backend'
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
```

Expect `0001_core` as the current revision. Each later schema change gets a new migration. The application does not create the tables itself.

Start the backend in this terminal with `.\.venv\Scripts\python.exe -m app`. In another PowerShell terminal, check readiness.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/ready'
```

Expect `status: ok`. Liveness at `/api/v1/health/live` checks only the API process. Readiness checks that the configured database accepts a query. Open [Swagger](http://127.0.0.1:8000/docs) to inspect the implemented routes.

For a small metadata API check, create a conversation in Swagger with `{"title":"My first conversation"}`. Copy its `id` into GET and PATCH routes. Add a message with `{"role":"user","content":"Hello"}` and list messages. This stores the text exactly as written and does not generate a reply.

## Run the safe automated tests

From the project root run `.\scripts\verify.ps1 -Stage 3`. The database tests use an in-memory SQLite database and a temporary SQLite migration database. They do not use the Neon URL in `.env`. The live Neon migration and readiness commands above are a separate manual check.

## Troubleshooting

- **503 from readiness** means the URL is absent, Neon is unavailable, or connectivity failed. Check the two values locally without sharing them.
- **Authentication failed** usually means the role/password or encoded URL is wrong. Copy fresh connection strings from Neon.
- **SSL error** means the string lost its SSL setting. Copy it again from Neon.
- **Migration failed** means the direct URL or permissions are wrong. Use the direct connection and inspect the terminal error locally.
- **422 from an API route** means an ID or request body is invalid. Swagger shows the required fields.
- **404 from an API route** means the record does not exist in the current workspace.
- **API unavailable in the frontend** means the API has stopped or its address does not match `VITE_API_BASE_URL`.
