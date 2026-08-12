<div align="center">

# 🦾 FitMind AI

### Your Personal AI Fitness Coach You Can Actually Trust

**The AI proposes. Our code verifies.**

An AI fitness coach that generates personalized 7-day workout plans — and an independent,
deterministic engine that *proves* each plan is safe, feasible, and goal-aligned before you
ever see it.

`Streamlit` · `Google Gemini` · `PostgreSQL` · `Pydantic` · `PyJWT` · `Plotly`

*Team 8 · Prodapt Hackathon · Group 8*

</div>

---

## The Problem

People struggle to maintain a consistent fitness routine. Generic plans ignore your goals,
fitness level, equipment, time, and injuries — and AI coaches can **confidently hallucinate
unsafe or impossible workouts**. An unsafe plan is worse than no plan.

## Our Answer

> LLMs can hallucinate an unsafe or impossible plan. So we treat the AI as an **untrusted
> proposer** and run its output through a **deterministic verifier** — the math and the safety
> rules are ours, not the model's. This score is computed by our code, independently.

FitMind AI generates a plan with Gemini, then scores it **0–100** with five rule-based checks.
A single unsafe exercise **overrides the verdict to FAIL**, no matter how good the numbers look.

---

## How It Works

```
        ┌──────────── CI/CD (GitHub Actions + Streamlit Cloud) ────────────┐
        │   push to GitHub → run tests → auto-deploy to Streamlit Cloud     │
        └───────────────────────────────┬──────────────────────────────────┘
                                         │ deploys
   ═══════════════════ RUNNING APP  (a request flows top → down) ═══════════════════

   1. PRESENTATION   app.py + ui/         login · profile form · plan + score cards
                          │ raw profile
                          ▼
   2. SECURITY       core/security.py     JWT auth  +  PII redaction
                          │ SAFE profile (PII removed)
                          ▼
   3. AI COACH       core/ai_coach.py     Gemini → strict JSON schema → retry on failure
                          │ candidate plan
                          ▼
   4. VERIFIER  ★    core/validator.py    5 deterministic checks → 0–100 → can OVERRIDE
                          │ verified plan + score
                          ▼
   5. DATA           database/            PostgreSQL · 3NF tables · plan as JSONB
```

Personal data is scrubbed in the **security layer** before it ever reaches the AI or the database.

---

## The Verification Engine (our differentiator)

The AI never grades its own work. Five deterministic checks each produce a 0–100 sub-score,
combined into a weighted **Plan Confidence Score**, visualized as a live radar chart.

| Check | Weight | What it computes |
|---|---|---|
| **Injury Safety** | 30% | Scans every exercise against the user's injuries. One unsafe move → **FAIL override**. |
| **Time Budget** | 20% | Recomputes session length from `sets × reps × rest`, compares to the user's cap. |
| **Equipment Fit** | 20% | Verifies every exercise uses only equipment the user has. |
| **Goal Alignment** | 15% | Measures what % of the plan matches the user's stated goal category. |
| **Weekly Balance** | 15% | Checks muscle-group volume to flag overtraining or imbalance. |

**Verdict:** `PASS` (≥80) · `REVIEW` (60–79) · `FAIL` (<60 or any safety violation)

> In testing, a plan scored **90/100** — but the safety check caught a jump-squat unsafe for a
> reported knee injury and **overrode the verdict to FAIL**. The AI would have shipped it. We didn't.

---

## Tech Stack & Why

| Technology | Role | Why chosen |
|---|---|---|
| **Streamlit** | UI | Rapid interactive Python UI; no separate frontend stack under time pressure. |
| **Google Gemini** | Plan generation | Schema-constrained structured output → reliable JSON plans. |
| **Pydantic** | Validation | Enforces the plan contract; malformed AI output is rejected and retried. |
| **PostgreSQL** | Persistence | 3NF integrity + JSONB flexibility in one engine. |
| **PyJWT** | Auth | Stateless, secure session tokens. |
| **Plotly** | Visualization | Renders the confidence radar; degrades gracefully if unavailable. |
| **GitHub Actions** | CI/CD | Every push is tested; `main` auto-deploys to Streamlit Cloud. |

---

## Project Structure

```
fitmind_ai/
├── app.py                  # Streamlit entry point — the integration pipeline
├── requirements.txt
├── .env                    # GEMINI_API_KEY, DB URI, JWT secret (never committed)
│
├── database/               # Data layer
│   ├── connection.py       # Postgres connection pooling
│   └── crud.py             # Read/write to 3NF tables
│
├── core/                   # Business logic & security
│   ├── security.py         # Facade → single import surface for app.py
│   ├── auth.py             # JWT generation / verification
│   ├── privacy.py          # PII redaction middleware
│   ├── ai_coach.py         # Gemini calls + Pydantic plan schema
│   └── validator.py        # ★ Deterministic verification engine + radar
│
└── ui/
    ├── components.py        # Reusable Streamlit widgets
    └── assets/
```

---

## Data Model (3NF)

```sql
users          (id PK, username, password_hash, fitness_level,
                minutes_per_day, current_plan JSONB, plan_updated_at)
user_goals     (id PK, user_id FK, goal)
user_injuries  (id PK, user_id FK, injury, notes)
user_resources (id PK, user_id FK, resource)
```

Single-valued attributes live on `users`; multi-valued attributes are normalized into child
tables with `ON DELETE CASCADE` (right-to-erasure by design). The generated plan is stored as
`JSONB`. All foreign keys are indexed.

---

## Running Locally

```bash
# 1. Clone
git clone https://github.com/Team8Prodapt/FITAI.git
cd FITAI

# 2. Install
pip install -r requirements.txt

# 3. Configure — create a .env file
#    GEMINI_API_KEY=your_key_here
#    DATABASE_URL=postgresql://user:pass@host:5432/fitmind
#    JWT_SECRET=your_secret_here

# 4. Run
streamlit run app.py
```

**Live demo:** deployed on Streamlit Community Cloud, auto-updated from the `main` branch.

---

## Security & Privacy

- **JWT authentication** gates every request.
- **PII redaction** scrubs names, contacts, and identifiers *before* data reaches the AI or DB.
- Only the **scrubbed profile** is used for generation and verification — no PII is persisted.
- **Passwords stored as hashes**, never plaintext.
- **Secrets** (API keys, DB URI, JWT secret) live in environment variables, excluded via `.gitignore`.

---

## Roadmap

Progress tracking · week-over-week plan adaptation · wearable integration · nutrition planning —
all supported by the existing schema.

---

<div align="center">

**FitMind AI — the fitness coach that proves its plans are safe before you sweat.**

</div>
