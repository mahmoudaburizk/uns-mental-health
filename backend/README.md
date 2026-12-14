# Uns backend (FastAPI)

Works on Python 3.9+ (3.12 recommended). Uses SQLite locally by default; set `DATABASE_URL` in `.env` for PostgreSQL.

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

## Claude (AI chat)

Set `ANTHROPIC_API_KEY` in `.env` (create a key at https://platform.claude.com). Model defaults to `claude-opus-5-5`
(`LLM_MODEL`), effort `low` (`LLM_EFFORT`). Without a key the chat still works: users get a fallback reply and the
local crisis-keyword check still raises risk flags. Add verified hotline numbers to `CRISIS_HOTLINES`.
