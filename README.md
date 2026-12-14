# Uns / أُنس

An AI mental-health support MVP in Arabic and English. It is the TM471 graduation project (AOU Egypt).

- **Users:** chat with an AI companion, get CBT and DBT exercises, track their mood and progress, and join an anonymous community.
- **Therapists:** review high-risk conversations that the system flags.
- **Admins:** manage users, exercises and reported content.

**Stack:** FastAPI + SQLAlchemy + Alembic, SQLite in development and PostgreSQL in production, the Claude API, React 19 + Vite + Tailwind, and i18next for Arabic RTL and English.

**Docs:** design is in `docs/Uns_Ch4_Detailed_Design.md` and test results in `docs/Uns_Ch5_Testing_and_Evaluation.md`.

## Run in development

Backend (first time: see `backend/README.md` for creating the venv, running the migration and the seed):

```bash
cd backend && .venv/bin/uvicorn app.main:app --port 8000 --reload
```

Frontend (hot reload on http://localhost:5173; it sends `/api` and `/admin` requests to the backend):

```bash
cd frontend && npm run dev
```

Optional: demo accounts and three weeks of data, for screenshots or a live demo. The password is saved to `backend/.env`.

```bash
cd backend && .venv/bin/python -m seed.demo
```

## Choosing the AI provider

The chat calls one LLM per message. It returns the emotion, the risk level and a reply, and falls back to a safe reply on any error. Set the provider in `backend/.env`:

| `LLM_PROVIDER` | Key | Notes |
|---|---|---|
| `anthropic` (default) | `ANTHROPIC_API_KEY` from console.anthropic.com | Model `LLM_MODEL` (default `claude-opus-5-5`) |
| `gemini` | `GEMINI_API_KEY` from Google AI Studio (aistudio.google.com) | Model `GEMINI_MODEL` (default `gemini-3.5-flash-lite`: the free tier of `gemini-3.5-flash` allows only 20 requests a day; thinking budget `GEMINI_THINKING_BUDGET=1024`). Set `GEMINI_VERTEX=true` only for a Vertex AI key |

The local crisis-keyword check runs no matter which provider is set, including when the AI is down or blocks a message.

## Tests

```bash
cd backend && .venv/bin/pytest -q
```

To run the same suite against PostgreSQL:

```bash
cd backend && TEST_DATABASE_URL="postgresql+psycopg://user:pass@localhost/uns_test" .venv/bin/pytest -q
```

## AI evaluation and performance (report 4.3.2–4.3.3)

```bash
cd backend && .venv/bin/python -m eval.evaluate --keywords-only   # free
cd backend && .venv/bin/python -m eval.evaluate --rescore         # free: new keyword check + saved LLM answers
cd backend && .venv/bin/python -m eval.evaluate --delay 7         # keyword check + the LLM in LLM_PROVIDER (delay: free-tier rate limit)
cd backend && .venv/bin/python -m eval.perf                       # endpoint timings; needs the server running
```

Results are written to `backend/eval/results/`.

## Report screenshots

This needs the backend running and serving the built app on port 8000, plus the demo data. It uses the Chrome installed on the machine.

```bash
cd frontend && npm run build && npm run screenshots
```

Screenshots are saved to `docs/screenshots/{ar,en,admin}/`.

## Deploy (one container + PostgreSQL)

1. Put the production secrets in `backend/.env`:
   - `JWT_SECRET`: a long random value;
   - `LLM_PROVIDER` and its key (`GEMINI_API_KEY` or `ANTHROPIC_API_KEY`);
   - `ADMIN_EMAIL` and `ADMIN_PASSWORD`;
   - `CRISIS_HOTLINES`.
2. Optionally set `POSTGRES_PASSWORD` in the shell or in a root `.env` file.
3. Start everything:

```bash
docker compose up --build -d
```

The app is then at http://localhost:8000: the React app at `/`, the API at `/api` and the admin panel at `/admin`. Every start runs the migrations and the seed automatically.

**Hosting on a platform** (for example Render or Railway): deploy this `Dockerfile` as a web service, attach a managed PostgreSQL database, and set these environment variables:
- `DATABASE_URL=postgresql+psycopg://…`
- `JWT_SECRET`
- `LLM_PROVIDER` and `GEMINI_API_KEY` (or `ANTHROPIC_API_KEY`)
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`
- `CRISIS_HOTLINES`

The container listens on `$PORT`. With `ENVIRONMENT=production` (the image's default) it refuses to start with the default JWT secret. Serve it over HTTPS only.

## Hosting on Railway or Render and the Android app

**Railway (no card needed):** New Project > Deploy from GitHub repo > this repo (it uses the Dockerfile and `railway.json`). Add a PostgreSQL database to the project, then set on the web service: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `JWT_SECRET`, `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CRISIS_HOTLINES`. Under Settings > Networking click Generate Domain.

**Website:** `render.yaml` is a Render Blueprint. In Render choose New > Blueprint, pick this repository, and fill in `GEMINI_API_KEY`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Render builds the Dockerfile, creates the PostgreSQL database and generates `JWT_SECRET`. The site can also be installed from the browser ("Add to Home screen"), because it is a PWA.

**Android APK:** the workflow `.github/workflows/android-apk.yml` wraps the hosted site in a Capacitor app. Run "Build Android APK" from the Actions tab with your Render URL; the APK is attached to the `apk-latest` release. The free Render plan sleeps after 15 minutes idle, so open the site a few minutes before a demo.
