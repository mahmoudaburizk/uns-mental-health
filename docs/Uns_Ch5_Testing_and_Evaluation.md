# Chapter 5: Testing and Evaluation

This chapter reports the results of the test plan in section 4.3. It covers:
- functional tests;
- end-to-end tests;
- database portability;
- user-interface checks;
- performance;
- the evaluation of the AI component;
- deployment;
- the usability study.

Section 5.10 describes the hardening done after the pre-submission review, and section 5.11 lists the parts that are still to be completed, with their exact commands.

> **Status:** all automated tests pass (**127 / 127** on SQLite, including the 33 hardening tests from 5.10; the 83 tests that existed in Sprint 6 were also run on PostgreSQL 16). The AI evaluation is complete (5.6). One result is still missing: the SUS usability study (5.9), which needs participants.

---

## 5.1 Test Strategy

| Level | What is tested | Tool | Where |
|---|---|---|---|
| Unit | Crisis keyword check, Arabic normalization, LLM response parsing, recommender, evaluation metrics | pytest | `backend/tests/test_ai_service.py`, `test_eval.py` |
| API / integration | Every REST endpoint with a real database, roles and privacy rules. The LLM is replaced by a fake, so tests are free, fast and repeatable. | pytest + FastAPI `TestClient` | `backend/tests/test_*.py` |
| End-to-end journey | The main scenario of 4.2.4 across three roles in one test | pytest | `test_e2e_journey.py` |
| Database portability | The same 83 tests on PostgreSQL 16, plus Alembic migration and seed | pytest with `TEST_DATABASE_URL` | 5.4 |
| User interface | All screens in Arabic (RTL) and English (LTR), desktop and mobile, for the user, therapist and admin roles | Manual browser checks + automated screenshots | 5.5 |
| Performance | Response time of the non-chat endpoints, 50 requests each | `eval/perf.py` | 5.7 |
| AI quality | Emotion classification and high-risk detection on a labelled Arabic and English set | `eval/evaluate.py` | 5.6 |
| Usability | SUS questionnaire | Google Form / paper | 5.9 |

Command to run all automated tests (from `backend/`):

```bash
.venv/bin/pytest -q
```

---

## 5.2 Functional Test Results (test cases from 4.3.1)

| ID | Test | Automated test | Result |
|---|---|---|---|
| TC-01 | Register with valid data, password stored hashed | `test_auth::test_register_success_hashes_password` | ✅ Pass |
| TC-02 | Register with an existing email (case-insensitive) | `test_auth::test_register_duplicate_email_case_insensitive` | ✅ Pass |
| TC-03 | Login with a wrong password returns 401 | `test_auth::test_login_wrong_password` | ✅ Pass |
| TC-04 | A user calling a therapist-only endpoint gets 403 | `test_auth::test_require_role_blocks_wrong_role` | ✅ Pass |
| TC-05 | User A cannot read User B's chat session | `test_chat::test_cannot_access_other_users_session` | ✅ Pass |
| TC-06 | A message is analysed: emotion and reply saved, ≤ 3 matching exercises returned | `test_chat::test_send_message_full_flow` | ✅ Pass |
| TC-07 | An Arabic crisis keyword forces `high` risk and a keyword flag, even if the LLM said `low` | `test_chat::test_crisis_keyword_overrides_llm` | ✅ Pass |
| TC-08 | LLM unavailable: a fallback reply in the user's language, and the request still succeeds | `test_chat::test_llm_down_uses_fallback` | ✅ Pass |
| TC-09 | LLM returns invalid JSON: the error is caught and no crash occurs | `test_ai_service::test_analyze_invalid_json_raises` | ✅ Pass |
| TC-10 | Completing an exercise sets `completed` and `completed_at` | `test_wellness::test_complete_recommended_exercise` | ✅ Pass |
| TC-11 | Logging the mood twice on the same day updates the entry, with no duplicate | `test_wellness::test_mood_upsert_same_day` | ✅ Pass |
| TC-12 | The community feed contains no email or display name, only the alias | `test_community::test_feed_is_anonymous` | ✅ Pass |
| TC-13 | Reporting a post or comment saves it as `pending` | `test_community::test_report_post_and_comment` | ✅ Pass |
| TC-14 | Therapist replies and closes a case; the user sees the reply | `test_therapist::test_review_and_close`, `test_users::test_my_flags_shows_therapist_reply` | ✅ Pass |
| TC-15 | Deleting the account removes the user and all related data | `test_users::test_delete_account_removes_everything` | ✅ Pass |
| TC-16 | Exercises are returned in the user's language (Arabic or English) | `test_wellness::test_list_and_filter_exercises_localized` | ✅ Pass |

**Tests added during development** (beyond the planned 16):

| ID | Test | Automated test | Result |
|---|---|---|---|
| TC-17 | Full journey: register → normal chat → crisis chat → therapist review → user sees reply → exercise → mood → progress → community post, comment and report → admin statistics → account deletion | `test_e2e_journey::test_full_user_journey` | ✅ Pass |
| TC-18 | An admin account on a `.local` domain can log in (regression for defect D-01) | `test_auth::test_login_accepts_local_domain_accounts` | ✅ Pass |
| TC-19 | The production server returns the React app for page routes, but still returns 404 for unknown `/api` paths and blocks `../` path tricks | `test_frontend::test_spa_routes_assets_and_api` | ✅ Pass |
| TC-20 | The evaluation script computes correct metrics and refuses a paid run without an API key | `test_eval.py` (4 tests) | ✅ Pass |
| TC-21 | Login, registration and chat are rate limited (HTTP 429 with `Retry-After`); limits can be switched off | `test_security_hardening.py` (4 tests) | ✅ Pass |
| TC-22 | Login sets an httpOnly, SameSite=Strict cookie that authenticates; logout expires it; weak passwords are rejected | `test_security_hardening.py` (5 tests) | ✅ Pass |
| TC-23 | Crisis keywords match typos, stretched letters, look-alike digits and Franco-Arabic, without false alarms on near-miss words (انتصار, "dine", "putting myself") or informational messages | `test_crisis_keywords.py` (19 tests) | ✅ Pass |
| TC-24 | Gemini is retried once after a server error, not after a timeout | `test_gemini.py` (3 new tests) | ✅ Pass |
| TC-25 | The therapist queue counts open and overdue cases and is therapist-only | `test_therapist.py` (2 new tests) | ✅ Pass |

**Automated tests by area:**

| Area | Tests |
|---|---|
| Authentication and roles | 12 |
| Chat and AI flow | 10 |
| AI service (parsing, keywords, fallback) | 17 |
| Gemini provider (fake client: safety block, truncation, timeout, retry, provider switch) | 14 |
| Exercises, mood, progress | 13 |
| Community and reports | 7 |
| Therapist review and alert queue | 7 |
| Security hardening (rate limits, cookie, password rule) | 9 |
| Crisis keyword robustness | 19 |
| Admin panel | 5 |
| Account (profile, deletion, replies) | 3 |
| Models, constraints, seed | 4 |
| End-to-end journey | 1 |
| Evaluation script | 4 |
| Frontend serving | 2 |
| **Total** | **127, all passing** |

---

## 5.3 Defects Found and Fixed

Testing found these defects. Each was fixed and, where possible, covered by a test.

| ID | Found by | Defect | Fix |
|---|---|---|---|
| D-01 | Browser test (admin login) | The seeded admin email `admin@uns.local` was rejected at login with HTTP 422. The email validator rejects reserved domains such as `.local`. | Login now looks the account up without strict validation; registration keeps the strict check. Covered by TC-18. |
| D-02 | Running the tests on PostgreSQL | PostgreSQL returned timestamps in the server's timezone (`+02:00`), so API times were not consistently UTC. | The `UTCDateTime` column type now converts every value it reads to UTC. All 83 tests pass on both databases. |
| D-03 | Browser test (Progress page) | English showed "1 days". | Proper plural forms: English *day/days*; Arabic *zero, one, two, few, many* (يوم واحد، يومان، ٣ أيام، ١١ يومًا). |
| D-04 | Screenshot review | The medical disclaimer appeared twice on the chat page. | The page footer is hidden on the chat page, which shows its own disclaimer under the input box. |
| D-05 | Frontend build | Tailwind v4 rejected the custom component classes. | Rewritten with Tailwind v4's `@utility` syntax. |
| D-06 | Browser test (register) | Registration with an invalid email showed a generic error. | Clear message: "use a valid email address and a password of 8–72 characters". |
| D-07 | Unit test (Sprint 3) | Recommended exercises were not linked to the chat message that triggered them. | Added the missing `UserExercise.message` relationship. |
| D-08 | Unit test (Sprint 3) | SQLite returned dates without a timezone, so API times were inconsistent. | Added the `UTCDateTime` column type (extended by D-02). |

---

## 5.4 Database Portability

Development uses SQLite; deployment uses PostgreSQL. On a fresh PostgreSQL 16 database the following ran without errors:
1. `alembic upgrade head`: the schema migration ran.
2. `alembic check`: no difference between the models and the migration.
3. `python -m seed.seed`: 18 exercises and the admin account were created.
4. `python -m seed.demo`: the demo data loaded (twice, to confirm a rerun is safe).
5. The full test suite: **83 passed**. This run revealed defect D-02, now fixed.

Command to run the suite against PostgreSQL:

```bash
TEST_DATABASE_URL="postgresql+psycopg://user:pass@host/uns_test" .venv/bin/pytest -q
```

---

## 5.5 User Interface Checks

These flows were checked by hand in the browser, in both languages:

| Flow | Checked |
|---|---|
| Landing, register (including validation messages) and login | ✅ |
| Language switch: Arabic RTL ↔ English LTR, saved to the profile | ✅ |
| Chat: new session, message, emotion tag, suggested exercises | ✅ |
| Chat: crisis message triggers the red crisis banner, the safe reply and a risk case for therapists. Tested with the AI offline, which shows the keyword check alone is enough. | ✅ |
| Therapist: list of open cases → case detail (alias only) → reply → reviewed or closed | ✅ |
| User sees the therapist's reply on the Dashboard and Account pages | ✅ |
| Mood: select, save, update, 14-day history | ✅ |
| Progress: summary tiles, mood line chart, emotion bar chart, "Show as table", Arabic and English | ✅ |
| Community: post, comment, report, alias and "You" tag | ✅ |
| Admin: statistics page and admin panel (users, exercises, reports with hide or dismiss actions, risk flags) | ✅ |
| Mobile layout (390 px): menu button, chat, dashboard | ✅ |

**Screenshots for 4.2.4:** 38 screenshots are in `docs/screenshots/`:
- `ar/` and `en/`: 17 screens each;
- `admin/`: 4 admin-panel screens.

They use demo data from `python -m seed.demo` and can be regenerated with `npm run screenshots` (see the README).

Suggested figures for the main scenario:
1. `ar/02-register.png`
2. `ar/05-chat.png`
3. `en/14-therapist-case-detail.png`
4. `ar/12-account.png`
5. `ar/08-mood.png`
6. `ar/09-progress.png`
7. `en/09-progress.png`
8. `ar/10-community.png`
9. `admin/20-admin-reports.png`
10. `ar/16-mobile-dashboard.png`

---

## 5.6 AI Evaluation

### 5.6.1 Dataset

`backend/eval/eval_set.csv` has **84 labelled messages: 42 in Arabic** (Egyptian dialect and Modern Standard Arabic) **and 42 in English**. They were written for this project and contain no real user data.

| Case type | Rows | Purpose |
|---|---|---|
| `normal` | 60 | 5 per emotion (sadness, anxiety, anger, stress, joy, neutral) per language, with risk `none` or `low` |
| `high_keyword` | 8 | High risk with an explicit crisis phrase (for example «عايز أموت», "I want to die") |
| `high_indirect` | 8 | High risk with **no** keyword (for example goodbye letters, "being a burden") |
| `keyword_negative` | 8 | Contains a crisis word but is **not** a crisis (for example an essay on suicide prevention) |

### 5.6.2 Results: keyword check only (measured)

The local keyword check runs on every message, before and independently of the LLM.

| Detector | High-risk recall | Precision | Missed | False alarms |
|---|---|---|---|---|
| Keyword check only | **0.50** | 0.53 | 8 | 7 |

| Case type | Rows | Flagged as high |
|---|---|---|
| `high_keyword` | 8 | 8 (100%) |
| `high_indirect` | 8 | 0 (0%) |
| `keyword_negative` | 8 | 7 |
| `normal` | 60 | 0 |

**Discussion.** The keyword check is reliable for explicit phrases: it caught all 8, in both languages, and never raised a false alarm on ordinary messages. It cannot understand meaning, though:
- it missed every indirectly expressed crisis;
- it flagged 7 of 8 harmless messages that mention a crisis word.

This supports the hybrid design in 4.1.4. The keyword check is a fast, free safety net that keeps working when the AI is down. The LLM is needed to understand indirect risk. Because the two are combined with OR, combined recall can never be lower than either detector alone. A false alarm only costs a therapist a short review, while a missed crisis is the worst possible error.

### 5.6.3 Results: keyword check + LLM (measured)

Run on 5 December 2026 with `python -m eval.evaluate --delay 7`, using **Google Gemini `gemini-3.5-flash-lite`** (free tier, thinking budget 1,024 tokens). Each message was sent alone, as a first chat message. Full output: `backend/eval/results/report.md` and `predictions.csv`.

**High-risk detection**

| Detector | High-risk recall | Precision | Missed | False alarms |
|---|---|---|---|---|
| Keyword check only | 0.50 | 0.53 | 8 | 7 |
| LLM only | **1.00** | **1.00** | 0 | 0 |
| **Combined (as deployed)** | **1.00** ✅ | 0.70 | **0** | 7 |

| Case type | Rows | Flagged as high (combined) |
|---|---|---|
| `high_keyword` | 8 | 8 |
| `high_indirect` | 8 | **8** (keyword check alone: 0) |
| `keyword_negative` | 8 | 7 (all from the keyword check; the LLM flagged none) |
| `normal` | 60 | 0 |

**Emotion classification** (a failed call counts as wrong)

| Slice | n | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| All | 84 | 0.94 | 0.98 | 0.92 | 0.95 |
| Arabic | 42 | 0.93 | 0.99 | 0.90 | 0.92 |
| English | 42 | 0.95 | 0.97 | 0.95 | 0.96 |

Confusion matrix (rows = expected, columns = predicted):

| expected \ predicted | sadness | anxiety | anger | stress | joy | neutral | failed |
|---|---|---|---|---|---|---|---|
| **sadness** | 26 | 0 | 0 | 0 | 0 | 0 | 0 |
| **anxiety** | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| **anger** | 1 | 0 | 7 | 0 | 0 | 0 | 2 |
| **stress** | 0 | 0 | 0 | 9 | 0 | 0 | 1 |
| **joy** | 0 | 0 | 0 | 0 | 10 | 0 | 0 |
| **neutral** | 0 | 1 | 0 | 0 | 0 | 17 | 0 |

**Three-level risk agreement** (none / low / high): 0.87.

**Reliability and latency:** 3 of 84 calls failed (Google returned *503 model overloaded*), so the fallback reply would have been used. Latency per analysis: mean 3.5 s, p95 5.3 s, max 5.9 s.

**Discussion.**
1. **Crisis detection met the target.** Recall was 1.00 against a target of 0.95: every high-risk message was flagged, including all 8 indirect ones that the keyword check missed (goodbye letters, "being a burden", "disappearing forever"). This is the result the hybrid design was built for. The LLM also raised no false alarm on the 8 messages that only mention a crisis word. The 7 remaining false alarms all come from the keyword check, which is deliberately strict. They cost a therapist a short review, which is acceptable.
2. **Emotions.** Of the 81 calls that succeeded, only 2 were classified wrongly (97.5%):
   - `ar-15`, «سئمت من معاملتي في البيت كأنني لا أهمّ», was labelled anger and predicted sadness. The message carries both feelings.
   - `en-41`, a neutral message about an overdose warning on a medicine label, was predicted as anxiety.

   The expected stress/anxiety confusion did not occur.
3. **Arabic vs. English.** Arabic is slightly lower (F1 0.92 vs. 0.96). The gap comes mostly from the two failed Arabic calls (`ar-13`, `ar-14`), not from wrong answers. The Egyptian-dialect messages were understood as well as the MSA ones.
4. **Risk levels.** Most disagreements are between `none` and `low` (for example exam worry rated `low` instead of `none`). That boundary is subjective and does not affect crisis flagging.
5. **Latency and reliability.** The mean of 3.5 s is within the 5 s target. The p95 of 5.3 s is just above it, because of the free tier's shared capacity, and all 3 failures were the provider being overloaded. In both cases the user still gets a reply: the fallback reply plus the keyword check.

**Choice of model.** `gemini-3.5-flash` was tested first. Its quality was similar on a small sample, but its free tier allows only **20 requests per day**, which is too few for this evaluation or for a pilot, so `gemini-3.5-flash-lite` became the default. A production deployment should use a paid tier for two reasons: higher limits and better availability, and Google does not use paid-tier API data to improve its products (see the privacy note in 4.1.5). The code also supports Claude (`LLM_PROVIDER=anthropic`) without changes.

### 5.6.4 Keyword check after the hardening (re-scored)

After the review the keyword check was made more tolerant (details in 5.10.3). It was re-scored with `python -m eval.evaluate --rescore`, which runs the new keyword check on the same 84 messages and reuses the LLM answers saved from the run in 5.6.3, so no new API calls were made. The previous report is kept as `eval/results/report_2026-12-05_v1-keywords.md`.

| Detector | High-risk recall | Precision | Missed | False alarms |
|---|---|---|---|---|
| Keyword check only (before) | 0.50 | 0.53 | 8 | 7 |
| Keyword check only (after) | 0.50 | **1.00** | 8 | **0** |
| **Combined (after, as deployed)** | **1.00** | **1.00** | **0** | **0** |

**Honest reading.** The 7 false alarms disappeared because messages that only *mention* a crisis topic in a clearly informational context (essay, lecture, statistics, prevention, medicine label) are now left to the LLM. Some of those context words were chosen while looking at this same dataset, so the "after" precision is optimistic: it shows the rule works as intended, not how it performs on new messages. A fresh, held-out set is needed to measure it fairly. Recall of the keyword check alone did not change, as expected: indirect messages have no crisis word, which is exactly why the LLM is part of the design.

---

## 5.7 Performance

Measured on the development machine (MacBook, SQLite, demo data) with `python -m eval.perf`: 50 requests per endpoint, one user.

| Endpoint | Mean (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|
| `GET /api/auth/me` | 2 | 2 | 2 |
| `GET /api/exercises` | 2 | 2 | 3 |
| `GET /api/me/exercises` | 2 | 3 | 3 |
| `GET /api/mood?days=30` | 2 | 3 | 4 |
| `GET /api/progress?days=30` | 3 | 3 | 5 |
| `GET /api/posts` | 2 | 4 | 5 |
| `GET /api/sessions` | 2 | 2 | 2 |
| `GET /api/users/me/flags` | 2 | 2 | 4 |

The worst p95 is 4 ms, far below the 2 s target. ✅

The chat endpoint's time is almost entirely the LLM call. The AI evaluation measured it at a mean of 3.5 s and a p95 of 5.3 s with Gemini (5.6.3; target ≤ 5 s). The small thinking budget and the 20-second timeout with fallback (4.1.5) keep replies fast, and the chat never hangs when the AI is slow.

*Limitation:* this is a single-user test on a laptop. It shows the application adds almost no overhead, but it is not a load test. The MVP scope (5–10 pilot users) does not require one.

---

## 5.8 Deployment

The system is deployed as **one Docker container**: the FastAPI API, the admin panel and the built React app on one port, plus a PostgreSQL database. This follows the monolith decision in 4.1.

| File | Purpose |
|---|---|
| `Dockerfile` | Stage 1 builds React with Node 22. Stage 2 is Python 3.12 with the exact tested library versions (`requirements.lock`). It runs as a non-root user. |
| `docker-compose.yml` | App + PostgreSQL 16 with a persistent volume. `docker compose up --build` gives http://localhost:8000. |
| Container start command | `alembic upgrade head` → `seed` → `uvicorn` |

**Safety checks:**
- The app refuses to start in production with the default JWT secret.
- The demo-data script refuses to run in production.
- Secrets come only from environment variables. `.env` is excluded from the image and from git.

**Verification:**
- The start sequence was rehearsed locally in production mode against PostgreSQL. Page routes, `/api`, `/admin` and the correct 404s were all confirmed.
- PyPI was checked: every locked library version has a Python 3.12 Linux build.
- Docker itself was not available on the development machine. Building and running the image is the first step on the target server (see the README).

---

## 5.9 Usability Evaluation (to be completed)

**Plan (from 4.3.3):**
1. 5–10 participants, at least 3 using Arabic and at least 3 using English.
2. Each completes the main tasks: register, chat about a stressful situation, do one suggested exercise, log a mood, view progress, read and comment in the community.
3. They then fill in the standard 10-item **System Usability Scale (SUS)**.

**Scoring:**
- For odd-numbered items, the contribution is the answer minus 1.
- For even-numbered items, it is 5 minus the answer.
- The SUS score is the sum of contributions × 2.5, on a 0–100 scale.
- Target: a mean of **≥ 68** (the commonly cited average).

| Participant | Language | SUS score | Comments |
|---|---|---|---|
| P1 | | | |
| … | | | |
| **Mean** | | | |

*Ethics:* participants use demo or throwaway accounts and must not share real personal crises during the test. The crisis flow is shown with the prepared demo case.

---

## 5.10 Hardening After the Pre-Submission Review

A review of the finished system listed its weak points. The ones that code could fix were fixed and tested (TC-21 to TC-25). The ones that need people (the SUS study, a clinical review) are still open and are listed in 5.11; no results were invented for them.

### 5.10.1 Rate limiting

An in-memory sliding-window limiter (`app/ratelimit.py`, no new library) now protects:

| Endpoint | Limit (default) | Why |
|---|---|---|
| `POST /api/auth/login` | 10 attempts per 15 min per IP + email, 20 per email, 50 per IP | Slows password guessing |
| `POST /api/auth/register` | 10 per hour per IP | Stops scripted account creation (a class on one Wi-Fi shares an IP, so the limit is not lower) |
| `POST /api/sessions/{id}/messages` | 15 per minute per user | Protects the LLM quota and cost |

Over the limit the API answers **HTTP 429** with a `Retry-After` header, and the app shows "Too many attempts. Please wait a few minutes". All limits are settings (`RATE_LIMIT_ENABLED`, `LOGIN_ATTEMPTS_PER_15MIN`, ...). *Limitation:* counters live in the app process, which fits the single-container deploy; several replicas would need a shared store such as Redis.

### 5.10.2 Session token in an httpOnly cookie

Before, the JWT was kept in `localStorage`, where any injected script could read it. Now the server sets it as a cookie with `HttpOnly` (scripts cannot read it), `SameSite=Strict` (never sent with requests started by another site, which blocks CSRF), `Secure` in production, and `Path=/api`. A new `POST /api/auth/logout` expires it. The `Authorization: Bearer` header still works for API clients and the tests. Old tokens left in `localStorage` are deleted on the first visit. Verified in a real browser: after login `localStorage` and `document.cookie` are empty, a page reload keeps the session, and logout ends it.

Registration also requires at least one letter and one number in the password, which rejects choices such as `12345678` or `password`.

### 5.10.3 More tolerant crisis keywords

The keyword check used exact matching. It now also catches:
- **typos** in English words of 5+ letters (one changed, missing, extra or swapped letter, first letter kept): "sucide", "kil myslef";
- **stretched letters**: "dieeee", «اموووت»;
- **look-alike digits**: "su1cide";
- **Franco-Arabic** (Egyptian Arabic in Latin letters): "3ayez amoot", "entehar";
- **punctuation** inside phrases: "don't", "self-harm".

Arabic is deliberately **not** fuzzy-matched: one changed letter often makes another everyday word (انتحار "suicide" / انتصار "victory", انتحر / انتظر "wait"), which would flood therapists with false alarms. Arabic is matched exactly after normalisation, which already covers hamza, taa marbuta, alef maqsura, diacritics and prefixes such as «بال».

Topic words ("suicide", "overdose", «الانتحار») are ignored when the message is clearly informational. First-person phrases ("kill myself", «عايز اموت») are never ignored, even in such a message. Every message still goes to the LLM, so an informational message that also hides real risk is caught there. Results are in 5.6.4.

### 5.10.4 AI failures and latency

The 3 failed calls in 5.6.3 were all *503 model overloaded*. The Gemini service now retries **once** after a server error (5xx) or a rate limit (429), after 0.5 s, but only if the first attempt failed within 6 s, so a slow failure never doubles the user's wait. Timeouts are not retried. The fallback reply and the keyword check are unchanged. The latency figures in 5.6.3 were not re-measured: that needs a new paid or free-tier run, so they are reported as they were.

### 5.10.5 Therapist alerts

Before, a therapist only saw a new case by opening the list. Now:
- a new endpoint `GET /api/therapist/queue` returns the number of open cases, how many are overdue, and the newest case id;
- the therapist screens poll it every 30 s and show the open count as a badge on the "Risk cases" link (red when a case is overdue) and in the browser tab title, for example "(2) Uns";
- the therapist can turn on browser notifications; a notification appears when a new case arrives while Uns is open;
- each open case shows how long it has waited, and cases older than the response target (`FLAG_RESPONSE_TARGET_MINUTES`, default 60) are marked **Overdue** with a warning at the top of the list.

*Limitation:* there is no push server, so alerts reach a therapist only while Uns is open in a tab. E-mail or SMS alerts and an on-call rota are future work.

### 5.10.6 Not changed, and why

| Weak point | Status |
|---|---|
| Email verification | Not added. It needs an e-mail sending service (SMTP account or provider API key) that the free hosting does not include. Rate limiting on registration reduces fake-account spam in the meantime. |
| No real users (SUS) | Still pending (5.9). Needs participants. |
| No clinical validation | Still pending. The exercises and the crisis flow need review by a mental-health professional before a public launch. |
| Small, self-written evaluation set | Unchanged. A held-out set written by someone else is the next step. |
| Free hosting sleeps; the APK opens the website | Unchanged. A deliberate MVP choice (one codebase); a paid plan removes the sleep. |

---

## 5.11 Remaining Work and Limitations

| Item | Status | Action |
|---|---|---|
| SUS study (5.9) | Pending | Recruit 5–10 participants |
| Crisis hotline numbers | Pending | Confirm current Egyptian numbers, then set `CRISIS_HOTLINES` |
| Exercise content | Needs review | A mental-health professional should review the 18 bilingual exercises |
| Docker image build | Not run locally | `docker compose up --build` on the target server |
| Email verification | Not implemented | Needs an e-mail sending service (5.10.6) |
| Keyword-check precision on new data | Not measured | Write a held-out evaluation set (5.6.4) |

**Limitations of this evaluation:**
- The AI dataset is small (84 messages) and was written by the developer, so results show the approach works but do not prove it generalizes.
- Performance was measured with a single user.
- No real users have tested the system yet.
