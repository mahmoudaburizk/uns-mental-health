# Uns: 3.4 System Modeling (MVP)

All diagrams are in Mermaid. Paste each block into https://mermaid.live, or use draw.io's Mermaid import, then export a PNG to put in the report.
They match the approved SRS: FastAPI + React + PostgreSQL, one Google Gemini API call, Arabic and English, and no Virtual EMDR.

---

## 3.4.1 Use Case Diagram

Mermaid has no native use-case diagram, so this uses a flowchart. Actors are drawn as circles and use cases as ovals.

```mermaid
flowchart LR
    Guest((Guest))
    User((User))
    Therapist((Therapist))
    Admin((Admin))
    LLM[["Google Gemini API (external)"]]

    subgraph Uns["Uns Mobile App"]
        direction TB
        UC1([Register])
        UC2([Log in / Log out])
        UC3([Switch language AR / EN])
        UC4([Chat with AI])
        UC5([Detect emotion and risk])
        UC6([Show crisis notice and raise risk flag])
        UC7([Get exercise recommendations])
        UC8([Do exercise and mark complete])
        UC9([Log daily mood])
        UC10([View progress])
        UC11([Post / comment anonymously])
        UC12([Report content])
        UC13([Read therapist reply])
        UC14([Delete my account])
        UC15([Review risk flags])
        UC16([Reply and close case])
        UC17([Manage users and therapists])
        UC18([Manage exercises])
        UC19([Moderate community])
        UC20([View statistics])
    end

    Guest --- UC1
    Guest --- UC3

    User --- UC2
    User --- UC3
    User --- UC4
    User --- UC8
    User --- UC9
    User --- UC10
    User --- UC11
    User --- UC12
    User --- UC13
    User --- UC14

    UC4 -.->|"«include»"| UC5
    UC4 -.->|"«include»"| UC7
    UC5 -.->|"«extend» high risk"| UC6
    UC5 --- LLM

    Therapist --- UC2
    Therapist --- UC15
    Therapist --- UC16
    UC16 -.->|"«include»"| UC15

    Admin --- UC2
    Admin --- UC17
    Admin --- UC18
    Admin --- UC19
    Admin --- UC20
```

---

## 3.4.2 Data Flow Diagram

### Level 0 (Context)

```mermaid
flowchart LR
    U[User] -- "messages, mood, posts" --> S(("0. Uns System"))
    S -- "AI replies, exercises, progress, crisis notice" --> U
    T[Therapist] -- "case replies, status" --> S
    S -- "open risk flags, flagged session" --> T
    A[Admin] -- "users, exercises, moderation" --> S
    S -- "statistics, reports" --> A
    S -- "anonymised message + context" --> L[Google Gemini API]
    L -- "emotion, risk level, reply" --> S
```

### Level 1

```mermaid
flowchart TB
    U[User]
    T[Therapist]
    A[Admin]
    L[Google Gemini API]

    P1(("1.0 Authenticate"))
    P2(("2.0 Process chat message"))
    P3(("3.0 Recommend exercises"))
    P4(("4.0 Track mood and progress"))
    P5(("5.0 Manage community"))
    P6(("6.0 Handle risk cases"))
    P7(("7.0 Administer system"))

    D1[("D1 Users")]
    D2[("D2 Sessions and Messages")]
    D3[("D3 Exercises and User Exercises")]
    D4[("D4 Mood Entries")]
    D5[("D5 Posts, Comments, Reports")]
    D6[("D6 Risk Flags")]

    U -- credentials --> P1
    P1 <--> D1
    P1 -- JWT token --> U

    U -- message text --> P2
    P2 -- "message + context" --> L
    L -- "emotion, risk, reply" --> P2
    P2 <--> D2
    P2 -- "reply, crisis notice" --> U
    P2 -- emotion --> P3
    P2 -- "high risk" --> P6

    P3 <--> D3
    P3 -- exercises --> U

    U -- "mood score, completed exercise" --> P4
    P4 <--> D4
    P4 <--> D3
    P4 -- "charts, history" --> U

    U -- "posts, comments, reports" --> P5
    P5 <--> D5
    P5 -- "feed (pseudonyms only)" --> U

    P6 <--> D6
    P6 -- "open flags + session" --> T
    T -- "reply, status" --> P6
    P6 -- "therapist reply" --> U

    A -- "management actions" --> P7
    P7 <--> D1
    P7 <--> D3
    P7 <--> D5
    P7 -- statistics --> A
```

---

## 3.4.3 Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ CHAT_SESSIONS : starts
    CHAT_SESSIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o| RISK_FLAGS : raises
    USERS |o--o{ RISK_FLAGS : "reviews (therapist)"
    USERS ||--o{ MOOD_ENTRIES : logs
    USERS ||--o{ USER_EXERCISES : receives
    EXERCISES ||--o{ USER_EXERCISES : "assigned as"
    MESSAGES |o--o{ USER_EXERCISES : triggers
    USERS ||--o{ POSTS : writes
    POSTS ||--o{ COMMENTS : has
    USERS ||--o{ COMMENTS : writes
    USERS ||--o{ REPORTS : files
    POSTS |o--o{ REPORTS : "reported in"
    COMMENTS |o--o{ REPORTS : "reported in"

    USERS {
        int id PK
        string email UK
        string password_hash
        string display_name
        string anon_alias UK "e.g. Anonymous-4821"
        string role "user | therapist | admin"
        string language "ar | en"
        bool is_active
        datetime created_at
    }
    CHAT_SESSIONS {
        int id PK
        int user_id FK
        string title
        datetime started_at
    }
    MESSAGES {
        int id PK
        int session_id FK
        string sender "user | bot"
        text content
        string emotion "sadness | anxiety | anger | stress | joy | neutral"
        string risk_level "none | low | high"
        datetime created_at
    }
    RISK_FLAGS {
        int id PK
        int message_id FK, UK
        int therapist_id FK "nullable"
        string source "llm | keyword"
        string status "open | reviewed | closed"
        text therapist_reply "nullable"
        datetime created_at
        datetime reviewed_at "nullable"
    }
    EXERCISES {
        int id PK
        string title_en
        string title_ar
        text steps_en
        text steps_ar
        string approach "CBT | DBT"
        string target_emotion
        int duration_min
        bool is_active
    }
    USER_EXERCISES {
        int id PK
        int user_id FK
        int exercise_id FK
        int message_id FK "nullable"
        string status "recommended | completed"
        datetime recommended_at
        datetime completed_at "nullable"
    }
    MOOD_ENTRIES {
        int id PK
        int user_id FK
        int score "1-5"
        text note "nullable"
        date entry_date
    }
    POSTS {
        int id PK
        int user_id FK
        text content
        bool is_hidden
        datetime created_at
    }
    COMMENTS {
        int id PK
        int post_id FK
        int user_id FK
        text content
        bool is_hidden
        datetime created_at
    }
    REPORTS {
        int id PK
        int reporter_id FK
        int post_id FK "nullable"
        int comment_id FK "nullable"
        string reason
        string status "pending | resolved"
        datetime created_at
    }
```

**Notes**
- **Anonymity:** posts and comments store `user_id` only for moderation and account deletion. The API returns only `anon_alias`, never the email or display name.
- **Risk flag:** each flag belongs to one message, and the session and user are found through that message. `therapist_id` stays empty until a therapist picks up the case.
- **Mood entries:** one per user per day, enforced by a unique constraint on `(user_id, entry_date)`.
- **Account deletion (FR-15):** deleting a user cascades to all of their rows.

---

## UML: Activity Diagram (main end-to-end user journey)

```mermaid
flowchart TD
    Start([Start]) --> Open[Open the Uns app]
    Open --> Lang[Choose language AR / EN]
    Lang --> HasAcc{Has account?}
    HasAcc -- No --> Reg[Register + accept disclaimer]
    Reg --> Login
    HasAcc -- Yes --> Login[Log in]
    Login --> Valid{Credentials valid?}
    Valid -- No --> Login
    Valid -- Yes --> Dash[Dashboard]

    Dash --> Chat[Open / start chat session]
    Chat --> Send[Type and send message]
    Send --> Analyze[System: keyword check + Gemini analysis]
    Analyze --> Risk{High risk?}
    Risk -- Yes --> Crisis[Show crisis notice + hotlines]
    Crisis --> Flag[Create risk flag for therapist]
    Flag --> Reply
    Risk -- No --> Reply[Show AI reply + recommended exercises]

    Reply --> More{Continue chatting?}
    More -- Yes --> Send
    More -- No --> DoEx{Do an exercise?}
    DoEx -- Yes --> Ex[Follow steps + mark complete]
    Ex --> Mood
    DoEx -- No --> Mood[Log daily mood]
    Mood --> Prog[View progress charts]
    Prog --> Comm{Visit community?}
    Comm -- Yes --> Post[Read / post / comment anonymously]
    Post --> Logout
    Comm -- No --> Logout[Log out]
    Logout --> Stop([End])
```

---

## UML: Sequence Diagram (core feature: send a chat message)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Uns Mobile App
    participant API as FastAPI Backend
    participant DB as PostgreSQL
    participant LLM as Google Gemini API

    U->>FE: Type message and press Send
    FE->>API: POST /api/sessions/{id}/messages (JWT, text)
    API->>API: Verify JWT and session ownership
    API->>DB: INSERT message (sender = user)
    API->>API: Crisis keyword check (Arabic + English)
    API->>DB: SELECT last 10 messages of session
    DB-->>API: Recent context
    API->>LLM: System prompt + context + message (no identity)
    alt Gemini responds
        LLM-->>API: JSON {emotion, risk_level, reply}
    else Timeout or error
        API->>API: Fallback reply in user language, risk from keywords
    end
    API->>DB: UPDATE user message (emotion, risk_level)
    API->>DB: INSERT message (sender = bot, reply)
    opt risk_level = high OR keyword match
        API->>DB: INSERT risk_flag (status = open)
    end
    API->>DB: SELECT exercises WHERE target_emotion = emotion LIMIT 3
    DB-->>API: Exercises (AR + EN)
    API->>DB: INSERT user_exercises (status = recommended)
    API-->>FE: 201 {reply, emotion, exercises, crisis_notice}
    FE-->>U: Show reply, exercise cards, crisis banner if needed
```

---

## UML: Class Diagram (domain models)

```mermaid
classDiagram
    direction LR

    class User {
        +int id
        +str email
        +str password_hash
        +str display_name
        +str anon_alias
        +Role role
        +Language language
        +bool is_active
        +datetime created_at
        +register(email, password, language) User
        +verify_password(password) bool
        +change_language(language) void
        +delete_account() void
    }

    class ChatSession {
        +int id
        +int user_id
        +str title
        +datetime started_at
        +add_message(sender, content) Message
        +recent_context(n) List~Message~
    }

    class Message {
        +int id
        +int session_id
        +Sender sender
        +str content
        +Emotion emotion
        +RiskLevel risk_level
        +datetime created_at
        +is_high_risk() bool
    }

    class AIService {
        +analyze(text, context, language) AnalysisResult
        +keyword_risk_check(text) bool
        +fallback_reply(language) str
    }

    class AnalysisResult {
        +Emotion emotion
        +RiskLevel risk_level
        +str reply
    }

    class RiskFlag {
        +int id
        +int message_id
        +int therapist_id
        +str source
        +FlagStatus status
        +str therapist_reply
        +datetime created_at
        +datetime reviewed_at
        +assign(therapist) void
        +reply(text) void
        +close() void
    }

    class Exercise {
        +int id
        +str title_en
        +str title_ar
        +str steps_en
        +str steps_ar
        +str approach
        +Emotion target_emotion
        +int duration_min
        +bool is_active
        +localized(language) dict
        +for_emotion(emotion, limit)$ List~Exercise~
    }

    class UserExercise {
        +int id
        +int user_id
        +int exercise_id
        +int message_id
        +str status
        +datetime recommended_at
        +datetime completed_at
        +mark_completed() void
    }

    class MoodEntry {
        +int id
        +int user_id
        +int score
        +str note
        +date entry_date
        +trend(user_id, days)$ List~MoodEntry~
    }

    class Post {
        +int id
        +int user_id
        +str content
        +bool is_hidden
        +datetime created_at
        +add_comment(user, content) Comment
        +hide() void
    }

    class Comment {
        +int id
        +int post_id
        +int user_id
        +str content
        +bool is_hidden
        +datetime created_at
        +hide() void
    }

    class Report {
        +int id
        +int reporter_id
        +int post_id
        +int comment_id
        +str reason
        +str status
        +datetime created_at
        +resolve() void
    }

    class Role {
        <<enumeration>>
        USER
        THERAPIST
        ADMIN
    }
    class Language {
        <<enumeration>>
        AR
        EN
    }
    class Emotion {
        <<enumeration>>
        SADNESS
        ANXIETY
        ANGER
        STRESS
        JOY
        NEUTRAL
    }
    class RiskLevel {
        <<enumeration>>
        NONE
        LOW
        HIGH
    }
    class FlagStatus {
        <<enumeration>>
        OPEN
        REVIEWED
        CLOSED
    }
    class Sender {
        <<enumeration>>
        USER
        BOT
    }

    User "1" --> "0..*" ChatSession : starts
    ChatSession "1" *-- "0..*" Message : contains
    Message "1" --> "0..1" RiskFlag : raises
    User "0..1" --> "0..*" RiskFlag : reviews
    User "1" --> "0..*" MoodEntry : logs
    User "1" --> "0..*" UserExercise : receives
    Exercise "1" --> "0..*" UserExercise : assigned as
    User "1" --> "0..*" Post : writes
    Post "1" *-- "0..*" Comment : has
    User "1" --> "0..*" Report : files
    AIService ..> AnalysisResult : returns
    AIService ..> Message : analyzes
    User ..> Role
    User ..> Language
    Message ..> Emotion
    Message ..> RiskLevel
    RiskFlag ..> FlagStatus
```
