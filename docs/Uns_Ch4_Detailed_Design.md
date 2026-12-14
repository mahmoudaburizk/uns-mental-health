# Uns: Chapter 4 Design, Implementation, and Testing (MVP)

This follows the TM471-B template: 4.1 Detailed Design, 4.2 Implementation (4.2.1–4.2.4), 4.3 Testing and 4.4 Summary.
It is consistent with the approved SRS and diagrams: FastAPI + SQLAdmin + React + PostgreSQL, one LLM API call, Arabic and English, and no Virtual EMDR.

---

## 4.1 Detailed Design

### 4.1.1 System Architecture

The system is built as one monolith with a single backend and a single database. The frontend is a separate static build because React needs one. There are no extra services.

```mermaid
flowchart LR
    subgraph Client["Browser (mobile / desktop)"]
        FE["React SPA<br/>Tailwind + react-i18next (AR/EN, RTL)"]
    end
    subgraph Server["Single server"]
        API["FastAPI app<br/>routers: auth, chat, wellness,<br/>community, therapist"]
        ADM["SQLAdmin panel /admin"]
        AI["AIService<br/>keyword check + LLM call"]
    end
    DB[("PostgreSQL")]
    LLM["LLM API (external)"]

    FE -- "HTTPS / JSON + JWT" --> API
    API --> AI
    AI -- "HTTPS" --> LLM
    API --> DB
    ADM --> DB
```

**Layers inside the backend:**
1. **Router:** handles HTTP, input validation with Pydantic, and role checks.
2. **Service:** business logic. Only the chat feature and the AI need their own service functions. Everything else can live directly in the routers.
3. **Model:** SQLAlchemy tables, matching the ERD in 3.4.3.

### 4.1.2 Project Folder Structure

```
uns/
├── Dockerfile                   # builds React, then runs FastAPI (one container)
├── docker-compose.yml           # app + PostgreSQL 16
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, include routers, mount SQLAdmin
│   │   ├── config.py            # settings from .env (DB URL, JWT secret, LLM provider/key/model)
│   │   ├── database.py          # engine, SessionLocal, get_db dependency
│   │   ├── models.py            # all SQLAlchemy models (10 tables, per ERD)
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── security.py          # bcrypt hashing, JWT create/verify, require_role()
│   │   ├── accounts.py          # shared user-creation helpers
│   │   ├── recommender.py       # exercise recommendation rule (4.1.6)
│   │   ├── admin.py             # SQLAdmin views + admin-only login backend
│   │   ├── frontend.py          # serves the built React app at "/"
│   │   ├── ai/
│   │   │   ├── service.py       # analyze(): keyword check + LLM call (Claude or Gemini) + fallback
│   │   │   ├── prompts.py       # system prompt (bilingual, JSON output contract), crisis notice
│   │   │   └── crisis_keywords.py  # Arabic + English crisis phrases
│   │   └── routers/
│   │       ├── auth.py          # register, login, me
│   │       ├── users.py         # update profile/language, delete account, my flags
│   │       ├── chat.py          # sessions + messages (core flow)
│   │       ├── wellness.py      # exercises, mood, progress
│   │       ├── community.py     # posts, comments, reports
│   │       ├── therapist.py     # risk flag review
│   │       └── admin_api.py     # admin statistics
│   ├── alembic/                 # DB migrations
│   ├── seed/
│   │   ├── exercises.json       # 18 bilingual CBT/DBT exercises
│   │   ├── seed.py              # loads exercises + creates first admin
│   │   └── demo.py              # demo accounts and data (development only)
│   ├── eval/
│   │   ├── eval_set.csv         # 84 labelled AR/EN messages for AI evaluation
│   │   ├── evaluate.py          # accuracy / precision / recall / F1, high-risk recall
│   │   ├── perf.py              # endpoint response times
│   │   └── results/             # evaluation and performance reports
│   ├── tests/                   # pytest (LLM mocked)
│   ├── requirements.txt         # direct dependencies
│   ├── requirements.lock        # exact tested versions (used by Docker)
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.js        # fetch wrapper (session in httpOnly cookie)
│   │   ├── i18n/                # index.js, ar.json, en.json
│   │   ├── context/AuthContext.jsx
│   │   ├── components/          # Layout (navbar, language switch, disclaimer), ProtectedRoute,
│   │   │                        # ReportButton, ui.jsx (shared cards, buttons, loaders)
│   │   ├── pages/
│   │   │   ├── Landing.jsx  Auth.jsx (login + register)  Dashboard.jsx
│   │   │   ├── Chat.jsx  Exercises.jsx  ExerciseDetail.jsx
│   │   │   ├── Mood.jsx  Progress.jsx  Community.jsx  PostDetail.jsx  Account.jsx  NotFound.jsx
│   │   │   ├── therapist/  Flags.jsx  FlagDetail.jsx
│   │   │   └── admin/  AdminHome.jsx (statistics)
│   │   ├── App.jsx              # routes
│   │   └── main.jsx
│   ├── scripts/screenshots.mjs  # report screenshots
│   ├── package.json
│   └── vite.config.js           # Tailwind 4 plugin, /api and /admin proxy
└── docs/                        # report chapters and screenshots
```

The admin manages data in **SQLAdmin** at `/admin`. The React app only adds a small admin home page (`/admin-home`) with statistics and a link to the panel.

### 4.1.3 API Endpoints

Every endpoint starts with `/api`. **Auth** shows who can call it: everyone (public), any logged-in user (any), the user role (user), the therapist role (therapist) or the admin role (admin).

| # | Method | Endpoint | Auth | Purpose | FR |
|---|---|---|---|---|---|
| 1 | POST | `/auth/register` | public | Create account (email, password, display_name, language, accepted_terms) | FR-01 |
| 2 | POST | `/auth/login` | public | Sets the JWT as an httpOnly cookie; returns role + language | FR-02 |
| 2b | POST | `/auth/logout` | public | Expires the session cookie | FR-02 |
| 3 | GET | `/auth/me` | any | Current user profile | FR-02 |
| 4 | PATCH | `/users/me` | any | Update display name / language | FR-03 |
| 5 | DELETE | `/users/me` | user | Delete account + all data (cascade) | FR-15 |
| 6 | GET | `/users/me/flags` | user | My flagged cases + therapist replies | FR-14 |
| 7 | GET | `/sessions` | user | List my chat sessions | FR-04 |
| 8 | POST | `/sessions` | user | Start new session | FR-04 |
| 9 | GET | `/sessions/{id}/messages` | user (owner) | Message history | FR-04 |
| 10 | POST | `/sessions/{id}/messages` | user (owner) | **Send message → AI reply, emotion, exercises, crisis notice** | FR-05–08 |
| 11 | GET | `/exercises?emotion=` | any | List active exercises (localized) | FR-08 |
| 12 | GET | `/exercises/{id}` | any | Exercise details (localized) | FR-09 |
| 13 | GET | `/me/exercises` | user | My recommended / completed exercises | FR-09 |
| 14 | POST | `/me/exercises/{id}/complete` | user | Mark a user_exercise as completed | FR-09 |
| 14b | POST | `/me/exercises` | user | Log an exercise done from the library (not from chat) | FR-09 |
| 15 | PUT | `/mood/today` | user | Create or update today's mood (score 1–5, note) | FR-10 |
| 16 | GET | `/mood?days=30` | user | Mood history for chart | FR-11 |
| 17 | GET | `/progress?days=30` | user | Summary: emotion counts, exercises completed, completion rate, mood avg, mood streak | FR-11 |
| 18 | GET | `/posts?page=` | user | Community feed (alias only) | FR-12 |
| 19 | POST | `/posts` | user | Create post | FR-12 |
| 20 | GET | `/posts/{id}` | user | Post + comments | FR-12 |
| 21 | POST | `/posts/{id}/comments` | user | Add comment | FR-12 |
| 22 | POST | `/reports` | user | Report a post or comment (`post_id` or `comment_id`, reason) | FR-13 |
| 23 | GET | `/therapist/flags?status=open` | therapist | Risk flag queue | FR-16 |
| 24 | GET | `/therapist/flags/{id}` | therapist | Flag + messages of that session only | FR-17 |
| 25 | PATCH | `/therapist/flags/{id}` | therapist | Reply + set status (reviewed / closed) | FR-18 |
| 25b | GET | `/therapist/queue` | therapist | Open and overdue case counts, polled for alerts | FR-16 |
| 26 | GET | `/admin/stats` | admin | Counts: users, sessions, open flags, pending reports | FR-22 |
| — | UI | `/admin` (SQLAdmin) | admin | Manage users, therapists, exercises, moderation | FR-19–21 |

**Example: endpoint 10 (the core flow)**

```json
// Request
POST /api/sessions/12/messages
Authorization: Bearer <jwt>
{ "content": "مش قادر أنام وحاسس بقلق طول الوقت" }

// Response 201
{
  "user_message": { "id": 301, "emotion": "anxiety", "risk_level": "low" },
  "bot_message":  { "id": 302, "content": "أنا سامعك... (reply in Arabic)" },
  "exercises": [
    { "user_exercise_id": 77, "exercise_id": 4, "title": "تمرين التنفس 4-7-8", "approach": "DBT", "duration_min": 5 }
  ],
  "crisis_notice": null
}
```

When the risk is high, `crisis_notice` contains the localized message and the hotline numbers, which come from config.

### 4.1.4 Core Logic: Message Handling (`chat.py` + `ai/service.py`)

```python
# Simplified outline of the core flow (sequence diagram 3.4, steps 3–20)
def send_message(session, content, user, db):
    user_msg = save_message(db, session, sender="user", content=content)

    keyword_hit = keyword_risk_check(content)            # local, Arabic + English
    context = last_messages(db, session, n=10)

    try:
        result = analyze(content, context, user.language) # one LLM call -> JSON
    except LLMError:
        result = AnalysisResult(emotion="neutral",
                                risk_level="high" if keyword_hit else "none",
                                reply=fallback_reply(user.language))

    if keyword_hit:
        result.risk_level = "high"                       # keywords always win

    user_msg.emotion, user_msg.risk_level = result.emotion, result.risk_level
    bot_msg = save_message(db, session, sender="bot", content=result.reply)

    if result.risk_level == "high":
        create_risk_flag(db, user_msg, source="keyword" if keyword_hit else "llm")

    exercises = recommend(db, user, user_msg, result.emotion, limit=3)
    db.commit()
    return build_response(user_msg, bot_msg, exercises, result.risk_level, user.language)
```

### 4.1.5 LLM Prompt Contract (`ai/prompts.py`)

**Rules in the system prompt:**
- You are Uns, a supportive, non-clinical wellbeing assistant.
- Reply in the user's language. Arabic includes Egyptian dialect.
- Never diagnose, never prescribe medication, and never claim to be a therapist.
- Keep replies short and empathetic (≤ 120 words), and suggest professional help when appropriate.
- Return **only** JSON in this format:

```json
{ "emotion": "sadness|anxiety|anger|stress|joy|neutral",
  "risk_level": "none|low|high",
  "reply": "<text in user's language>" }
```

The backend validates the JSON with a Pydantic model. If parsing fails, it uses the fallback reply.
**Privacy:** the LLM receives only the message text and recent context, never the email, name or ID. Note for the Gemini free tier: Google may use the content of free-tier requests to improve its products, so a real deployment should use a paid tier (or Claude), where API data is not used for training.
The model name and API key are set in `.env`, so you can change provider without changing code.

### 4.1.6 Exercise Recommendation Rule

There is no ML here, just a simple rule:
1. Select active exercises where `target_emotion` = the detected emotion.
2. Skip any the user already received in the last 24 hours.
3. Take up to 3, mixing CBT and DBT where possible.
4. Store each as a `user_exercise` with status `recommended`.

The `neutral` and `joy` emotions map to general wellbeing exercises such as gratitude journaling and mindful breathing.

### 4.1.7 Security and Roles
- Passwords are hashed with **bcrypt** and must have at least 8 characters with a letter and a number. A **JWT** access token lasts 24 hours. The browser receives it as an `HttpOnly`, `SameSite=Strict` cookie (scripts cannot read it, other sites cannot use it); API clients may send it as `Authorization: Bearer`.
- Login, registration and chat messages are **rate limited** (HTTP 429), see 5.10.1.
- A `require_role("user" | "therapist" | "admin")` dependency protects each router.
- Ownership checks: a user can only access their own sessions, mood entries and user exercises.
- SQLAdmin uses its own login backend that accepts **admin** accounts only.
- CORS is limited to the frontend's domain. All secrets live in `.env`, which is never committed.

### 4.1.8 Bilingual Design (AR / EN)
- The interface text is in `i18n/ar.json` and `i18n/en.json`. Switching language sets `<html dir="rtl|ltr" lang="ar|en">`.
- Tailwind's logical utilities (`ms-*`, `me-*`, `text-start`) mirror the layout automatically.
- Exercises are stored in both languages in the database, and the API returns the version matching the user's language.
- AI replies match the language of the user's message.
- The font is **Cairo** or **IBM Plex Sans Arabic**, both of which cover Arabic and Latin text.

---

## 4.2 Implementation

### 4.2.1 Experimental Setup

| Item | Version / Value |
|---|---|
| OS (dev) | macOS (development); Linux container (deployment) |
| Python | 3.9+ supported; 3.12 in the Docker image, with the exact tested versions in `requirements.lock` |
| Backend libs | fastapi, uvicorn, sqlalchemy 2, alembic, psycopg 3, pydantic-settings, bcrypt, PyJWT, sqladmin, anthropic / google-genai (LLM call) |
| LLM provider | Chosen in `.env` (`LLM_PROVIDER`): Google Gemini (`gemini-3.5-flash-lite`, free tier from Google AI Studio) or Anthropic Claude (`claude-opus-5-5`). Both return the same JSON contract (4.1.5), so the chat code does not change |
| Node.js | 22 (used to build the frontend in the Dockerfile) |
| Frontend libs | React 19, react-router-dom 7, Tailwind CSS 4, i18next + react-i18next, Recharts 3, Vite 8 |
| Database | PostgreSQL 16 in deployment; SQLite for local development and the default test run |
| Testing | pytest, FastAPI TestClient |
| Hosting | One Docker container (FastAPI API + SQLAdmin + the built React app on one port) plus PostgreSQL, with `docker compose` or a platform such as Render or Railway (5.8) |

**`backend/.env.example`** (copy it to `backend/.env` and fill in the values)
```
DATABASE_URL=sqlite:///./uns.db        # or postgresql+psycopg://uns:<password>@localhost:5432/uns
JWT_SECRET=change-me-to-a-long-random-value
ENVIRONMENT=development
FRONTEND_ORIGIN=http://localhost:5173
LLM_PROVIDER=gemini                    # or anthropic
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
ANTHROPIC_API_KEY=
LLM_MODEL=claude-opus-5-5
CRISIS_HOTLINES=
ADMIN_EMAIL=
ADMIN_PASSWORD=
```

**Run locally**
```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/alembic upgrade head && .venv/bin/python -m seed.seed && .venv/bin/uvicorn app.main:app --reload
```
```bash
cd frontend && npm install && npm run dev
```

### 4.2.2 Description of Datasets

The project does not train a model. It uses two small datasets prepared by the developer:

1. **Exercise content (`seed/exercises.json`)**
   - 18 exercises: 3 for each of the 6 emotions (sadness, anxiety, anger, stress, joy, neutral), 7 CBT and 11 DBT.
   - Examples: thought record, cognitive reframing, behavioural activation, 4-7-8 breathing, TIPP, 5-4-3-2-1 grounding, opposite action, and the "STOP" skill.
   - Each exercise has a title and steps in both Arabic and English, an approach (CBT or DBT), a target emotion and a duration. The content was based on reputable sources (NHS, APA, Linehan's DBT skills). It has not yet been reviewed by a mental-health professional (5.11).
2. **AI evaluation set (`eval/eval_set.csv`)**
   - 84 short messages: 42 in Arabic (Modern Standard and Egyptian dialect) and 42 in English, all written and labelled by the developer. No real user data is used.
   - Columns: `id, language, text, emotion, risk_level, case_type`.
   - Emotion labels: sadness 26, neutral 18, and 10 each of anxiety, anger, stress and joy.
   - Case types: 60 `normal` messages; 8 `high_keyword` (high risk, containing a crisis word); 8 `high_indirect` (high risk, with no crisis word, such as a goodbye letter); and 8 `keyword_negative` (a crisis word in a safe context, to measure false alarms).
   - Results are in 5.6.

### 4.2.3 User Interface

| Screen | Route | Role | Key elements | Screenshot |
|---|---|---|---|---|
| Landing | `/` | Guest | About Uns, disclaimer, language switch, Login/Register | `01-landing` |
| Register / Login | `/register`, `/login` | Guest | Form, consent checkbox, language choice | `02-register`, `03-login` |
| Dashboard | `/dashboard` | User | Today's mood prompt, quick links, last session, therapist replies | `04-dashboard` |
| Chat | `/chat/:sessionId?` | User | Session list, message bubbles, emotion tag, exercise cards, **crisis banner**, fixed disclaimer | `05-chat` |
| Exercises | `/exercises`, `/exercises/:id` | User | Recommended/completed tabs, steps, "Mark complete" | `06-exercises`, `07-exercise-detail` |
| Mood | `/mood` | User | 1–5 emoji scale + note, 14-day history | `08-mood` |
| Progress | `/progress` | User | Summary tiles, mood line chart, emotion bar chart, "Show as table" | `09-progress` |
| Community | `/community`, `/community/:id` | User | Feed with aliases, new post, comments, report button | `10-community`, `11-post-detail` |
| Account | `/account` | User | Language, display name, my therapist replies, delete account | `12-account` |
| Therapist cases | `/therapist`, `/therapist/flags/:id` | Therapist | Open cases list, session transcript (alias only), reply box, status | `13-therapist-cases`, `14-therapist-case-detail` |
| Admin home | `/admin-home` | Admin | Statistics and a link to the admin panel | `15-admin-home` |
| Admin panel | `/admin` (SQLAdmin) | Admin | Users, exercises, reports (hide or dismiss), risk flags | `admin/18`–`21` |
| Mobile | all user screens at 390 px | User | Menu button, chat, dashboard | `16-mobile-dashboard`, `17-mobile-chat` |

Every screen exists in Arabic (RTL) and English (LTR). The screenshots are in `docs/screenshots/ar/` and `docs/screenshots/en/` (17 each) and `docs/screenshots/admin/` (4). They use the demo data from `python -m seed.demo` and are regenerated with `npm run screenshots`.

Figure 4.1: Chat screen in Arabic, showing the emotion tag on each user message.

![Chat (Arabic)](screenshots/ar/05-chat.png)

Figure 4.2: Progress screen in English.

![Progress (English)](screenshots/en/09-progress.png)

Figure 4.3: Community feed in Arabic, with aliases only.

![Community (Arabic)](screenshots/ar/10-community.png)

Figure 4.4: Mobile dashboard in Arabic (390 px).

![Mobile dashboard (Arabic)](screenshots/ar/16-mobile-dashboard.png)

### 4.2.4 Application

The system was built in six sprints:

| Sprint | Deliverable |
|---|---|
| 1 | Project setup, models + migrations, auth (register/login/JWT), seed script |
| 2 | Chat: sessions, messages, AIService (LLM + keywords + fallback), crisis flag |
| 3 | Exercise recommendation + completion, mood, progress endpoints |
| 4 | Community (posts, comments, reports), therapist endpoints, SQLAdmin |
| 5 | React UI + i18n/RTL for all screens |
| 6 | Tests, AI evaluation script, deployment, screenshots for the report |

The running system is a single FastAPI process that serves the REST API at `/api`, the SQLAdmin panel at `/admin` and the built React app at `/`. It connects to PostgreSQL (or SQLite in development) and calls one LLM per chat message. Three roles use it: users, therapists and admins.

**Main scenario.** The walkthrough below uses the demo accounts and data from `python -m seed.demo`.

1. **Register.** A new user opens Uns, picks Arabic or English, and registers with an email, a password, a display name and the disclaimer checkbox (Figure 4.5). The interface switches direction (RTL or LTR) with the language.

   ![Register (Arabic)](screenshots/ar/02-register.png)

2. **Chat.** On the chat page the user writes about a stressful situation, here exam pressure. Each message goes through the local crisis-keyword check and one LLM call, which returns the emotion, the risk level and a reply in the user's language. The emotion appears as a tag under the message, and up to three matching exercises are suggested (Figure 4.1). A fixed disclaimer stays under the input box.

3. **High-risk message.** When a message is high risk, by keyword or by the LLM, the user gets a safe reply and a red crisis banner with hotline numbers, and a risk case is created for the therapists. The keyword check works even when the AI is offline (5.5).

4. **Therapist review.** The therapist sees the open case in the list, opens it and reads only that conversation, under an anonymous alias, with the flagged message highlighted (Figure 4.6). The therapist writes a supportive reply and marks the case reviewed or closed.

   ![Therapist case detail (English)](screenshots/en/14-therapist-case-detail.png)

5. **The user reads the reply** on the Dashboard and Account pages (Figure 4.7).

   ![Account (Arabic)](screenshots/ar/12-account.png)

6. **Mood and progress.** The user logs today's mood on a 1–5 scale with an optional note (Figure 4.8), and the Progress page shows the mood trend, the emotions detected in chat and the exercises completed (Figure 4.2).

   ![Mood (Arabic)](screenshots/ar/08-mood.png)

7. **Community and moderation.** The user reads and comments on anonymous posts and can report one (Figure 4.3). The admin hides or dismisses reports in the admin panel (Figure 4.9).

   ![Admin reports](screenshots/admin/20-admin-reports.png)

The figure numbers above are suggestions. Renumber them to match the rest of the report.

---

## 4.3 Testing

### 4.3.1 Functional Test Cases (pytest + TestClient, LLM mocked)

| ID | Test | Expected result | FR |
|---|---|---|---|
| TC-01 | Register with valid data | 201, user created, password stored hashed | FR-01 |
| TC-02 | Register with an existing email | 400 | FR-01 |
| TC-03 | Login wrong password | 401 | FR-02 |
| TC-04 | User calls `/therapist/flags` | 403 | Security |
| TC-05 | User A reads User B's session | 404 / 403 | Privacy |
| TC-06 | Send message, LLM returns `anxiety` | Emotion saved, bot reply saved, ≤3 anxiety exercises returned | FR-05–08 |
| TC-07 | Send message containing crisis keyword (AR) | `risk_level=high`, flag created (source=keyword), crisis notice returned | FR-07 |
| TC-08 | LLM timeout | Fallback reply in user's language, request still succeeds | NFR Reliability |
| TC-09 | LLM returns invalid JSON | Fallback used, no crash | NFR Reliability |
| TC-10 | Mark exercise complete | Status `completed`, `completed_at` set | FR-09 |
| TC-11 | Mood logged twice same day | Second call updates, no duplicate | FR-10 |
| TC-12 | Get community feed | No email / display_name in response, alias only | FR-12, Privacy |
| TC-13 | Report a post | Report saved as `pending` | FR-13 |
| TC-14 | Therapist replies + closes flag | Status `closed`; user sees reply in `/users/me/flags` | FR-14, FR-18 |
| TC-15 | Delete account | User and all related rows removed | FR-15 |
| TC-16 | Switch language to AR | Exercises returned in Arabic | FR-03 |

### 4.3.2 AI Evaluation
- `eval/evaluate.py` runs the real `AIService` on `eval_set.csv` and reports:
  - **Accuracy, macro Precision, Recall and F1** for emotion, overall and separately for Arabic and English;
  - a **confusion matrix**;
  - **Recall on high-risk messages**. This is the most important number, because missing a crisis is the worst possible error. Target: at least 0.95, counting the keyword check and the LLM together.

### 4.3.3 Performance and Usability
- **Performance:** average and 95th-percentile response time of the chat endpoint over 50 requests. Targets: ≤ 5 s for chat, ≤ 2 s for other endpoints.
- **Usability:** a SUS questionnaire with 5–10 users, covering both languages. Target: a score of at least 68.

---

## 4.4 Summary

This chapter presented the detailed design of Uns:
- a single FastAPI backend, with a React frontend that supports Arabic and English;
- 27 REST endpoints mapped to the functional requirements;
- a core chat flow that combines a local crisis-keyword check with one LLM call returning structured JSON;
- a simple rule for recommending exercises;
- role-based security.

It also described the setup, the datasets, the user interface screens and the testing plan, which covers functional tests, AI evaluation metrics, performance and usability.
