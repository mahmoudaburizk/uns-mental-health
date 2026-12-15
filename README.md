# Uns / أُنس

An AI mental-health support mobile app (Android) in Arabic and English. It is the TM471 graduation project (AOU Egypt).

- **Users:** chat with an AI companion, get CBT and DBT exercises, track their mood and progress, and join an anonymous community.
- **Therapists:** review high-risk conversations that the system flags.
- **Admins:** manage users, exercises and reported content.

**Stack:** Android app built with React 19 + Vite + Tailwind and packaged with Capacitor, i18next for Arabic RTL and English; backend FastAPI + SQLAlchemy + Alembic, SQLite in development and PostgreSQL in production; Google Gemini for the AI chat.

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

## AI chat (Google Gemini)

The chat makes one Google Gemini call per message. It returns the emotion, the risk level and a reply, and falls back to a safe reply on any error. Set in `backend/.env`:

- `GEMINI_API_KEY` from Google AI Studio (aistudio.google.com).
- `GEMINI_MODEL` (default `gemini-3.5-flash-lite`: the free tier of `gemini-3.5-flash` allows only 20 requests a day; thinking budget `GEMINI_THINKING_BUDGET=1024`). Set `GEMINI_VERTEX=true` only for a Vertex AI key.

The local crisis-keyword check always runs, including when Gemini is down or blocks a message.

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
cd backend && .venv/bin/python -m eval.evaluate --delay 7         # keyword check + Gemini (delay: free-tier rate limit)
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
   - `GEMINI_API_KEY`;
   - `ADMIN_EMAIL` and `ADMIN_PASSWORD`;
   - `CRISIS_HOTLINES`.
2. Optionally set `POSTGRES_PASSWORD` in the shell or in a root `.env` file.
3. Start everything:

```bash
docker compose up --build -d
```

The backend is then at http://localhost:8000: the app screens at `/`, the API at `/api` and the admin panel at `/admin`. Every start runs the migrations and the seed automatically.

**Hosting on a platform** (for example Render or Railway): deploy this `Dockerfile` as a web service, attach a managed PostgreSQL database, and set these environment variables:
- `DATABASE_URL=postgresql+psycopg://…`
- `JWT_SECRET`
- `GEMINI_API_KEY`
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`
- `CRISIS_HOTLINES`

The container listens on `$PORT`. With `ENVIRONMENT=production` (the image's default) it refuses to start with the default JWT secret. Serve it over HTTPS only.

## Hosting the backend and building the Android app

**Railway (no card needed):** New Project > Deploy from GitHub repo > this repo (it uses the Dockerfile and `railway.json`). Add a PostgreSQL database to the project, then set on the web service: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `JWT_SECRET`, `GEMINI_API_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CRISIS_HOTLINES`. Under Settings > Networking click Generate Domain.

**Render:** `render.yaml` is a Render Blueprint for the same backend. In Render choose New > Blueprint, pick this repository, and fill in `GEMINI_API_KEY`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`.

**Android APK:** the workflow `.github/workflows/android-apk.yml` builds the Uns Android app with Capacitor; the app loads its screens and data from the hosted backend. Run "Build Android APK" from the Actions tab; the APK is attached to the `apk-latest` release. The free hosting plan sleeps when idle, so open the app a few minutes before a demo.
