# Splitty

A minimal, web-only Splitwise clone: track shared expenses in groups and
settle up with the fewest possible payments. Built with FastAPI + htmx
(server-rendered HTML, no frontend build step) and Google OAuth for sign-in.

## Features

- Sign in with Google (no passwords to manage)
- Groups (e.g. "Roommates", "Japan Trip"), joined via a shareable invite link
- Add/edit/delete expenses, split equally among chosen participants
- Multiple currencies (tracked and simplified separately per currency — see
  "Known limitations" below)
- Debt simplification: balances are reduced to the minimum number of
  payments needed to settle up (classic greedy min-cash-flow algorithm),
  plus a manual "record a payment" form for partial/off-book payments

## Tech stack

- **FastAPI** + **Jinja2** templates rendered server-side, **htmx** for
  partial page updates (add/edit/delete expense and settle-up all update
  in place without a full page reload or any custom JS)
- **PostgreSQL** via SQLAlchemy (works with any Postgres host; designed
  with Neon/Supabase's serverless/pooled connection strings in mind)
- **Authlib** for the Google OAuth flow; sessions are signed cookies
  (`itsdangerous` via Starlette's `SessionMiddleware`) — no server-side
  session store needed, which keeps it compatible with serverless hosting
- **Pico.css** + htmx loaded from CDN — no `npm install` / build step

## Local setup

1. **Python deps**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Database.** Any Postgres works for local dev. Easiest is a local
   container:

   ```bash
   docker run --name splitty-db -e POSTGRES_PASSWORD=splitty -e POSTGRES_DB=splitty -p 5432:5432 -d postgres:16
   ```

3. **Google OAuth client.** In the
   [Google Cloud Console](https://console.cloud.google.com/apis/credentials):
   - Create an **OAuth client ID** of type **Web application**.
   - Authorized JavaScript origin: `http://localhost:8000`
   - Authorized redirect URI: `http://localhost:8000/auth/callback`
   - Copy the generated Client ID and Client Secret.

4. **Environment.** Copy `.env.example` to `.env` and fill in
   `DATABASE_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and a random
   `SESSION_SECRET_KEY` (`openssl rand -hex 32`). Leave `BASE_URL` as
   `http://localhost:8000` for local dev.

5. **Run it.**

   ```bash
   uvicorn app.main:app --reload
   ```

   Tables are created automatically on startup (`Base.metadata.create_all`)
   — there's no separate migration step for this MVP.

## Deploying to Vercel + Neon/Supabase

1. Create a Postgres database on [Neon](https://neon.tech) or
   [Supabase](https://supabase.com) and grab its connection string. Use the
   **pooled** connection string (Neon: the "pooled connection" toggle;
   Supabase: the "Transaction" pooler URI on port 6543) — this matters
   because each Vercel function invocation opens a fresh DB connection, and
   a pgbouncer-style pooler is what keeps that from exhausting Postgres'
   connection limit.
2. Push this repo to GitHub and import it into Vercel (Vercel auto-detects
   `api/index.py` as a Python serverless function; `vercel.json` routes all
   traffic to it).
3. In Vercel's project settings, add the environment variables from
   `.env.example`: `DATABASE_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
   `SESSION_SECRET_KEY`, and `BASE_URL` (set this to your final
   `https://your-app.vercel.app` — or custom domain — **before** the first
   deploy, since it's used to build the OAuth redirect URI).
4. In the Google Cloud Console, add `https://your-app.vercel.app` as an
   authorized JS origin and `https://your-app.vercel.app/auth/callback` as
   an authorized redirect URI.
5. Deploy. Tables are created automatically on first request.

## Known limitations / MVP tradeoffs

These were simplifications made to keep the app small; noting them so
they're easy to revisit later:

- **Equal splits only.** Expenses split evenly across selected
  participants (with leftover cents deterministically assigned so shares
  always sum exactly to the total). No exact-amount or percentage splits.
- **No currency conversion.** Each currency is tracked and simplified
  independently within a group (e.g. a group can show "you owe €12" and
  separately "you're owed $8"). There's no exchange-rate lookup to combine
  them into one number.
- **No migrations tool.** Schema changes currently mean editing
  `app/models.py` and relying on `create_all` for new tables; it will not
  alter existing tables. Fine for a fresh MVP; would want Alembic before
  this sees real schema churn.
- **Any group member can edit/delete any expense** in the group (matches
  real Splitwise's default behavior) and can regenerate the invite link.
  There's no "admin" role.
- **No group member removal** from the UI once joined.

## Ideas for later (not built)

- Exact-amount / percentage / "by shares" splitting, not just equal
- Expense categories and/or receipt photo uploads
- Recurring expenses
- Activity feed / comments on expenses
- Push/email notifications when someone adds an expense or settles up
- Exchange-rate-aware "total balance" across currencies
