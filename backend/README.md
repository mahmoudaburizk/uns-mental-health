# Uns backend (FastAPI)

Works on Python 3.9+ (3.12 recommended). Needs a PostgreSQL database: set `DATABASE_URL` in `.env` (or run `docker compose up db`). Tests use the database in `TEST_DATABASE_URL` (default `uns_test` on localhost).

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then edit secrets / admin account
alembic upgrade head        # create tables
python -m seed.seed         # 18 bilingual exercises + first admin
uvicorn app.main:app --reload
```

- API docs (Swagger): http://localhost:8000/docs
- Tests: `python -m pytest -q`
- New migration after editing `app/models.py`: `alembic revision --autogenerate -m "message"` then `alembic upgrade head`

## Gemini (AI chat)

Set `GEMINI_API_KEY` in `.env` (create a free key at https://aistudio.google.com). Model defaults to
`gemini-3.5-flash-lite` (`GEMINI_MODEL`). Without a key the chat still works: users get a fallback reply and the
local crisis-keyword check still raises risk flags. Add verified hotline numbers to `CRISIS_HOTLINES`.
