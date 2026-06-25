# 🛡️ Culture Shield Agent

> **A privacy-first AI agent that monitors workplace communication tone across Slack, Teams, Jira, GitHub and more — detecting burnout, aggression, and friction signals — then generates aggregate culture briefings safe for executive and HR consumption. No individual profiling. Ever.**

---

## 📸 Overview

Most companies notice culture problems too late — after key resignations, performance drops, or public incidents. Culture Shield ingests communication events from public workplace channels, analyzes tone using a deterministic lexicon engine, computes aggregate psychological safety, burnout, and friction indices — and generates a weekly briefing with severity rating and concrete recommendations.

Built with privacy as a hard constraint: all authors are pseudonymized on ingest, outputs are aggregate-only, and the system explicitly refuses to infer individual behavior from small samples.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│     FastAPI REST API                                        │
│     POST /events/batch · POST /briefings · GET /briefings   │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                  CultureShieldService                       │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Ingest Pipeline                                     │   │
│  │  1. Validate event (Pydantic, 500 max per batch)     │   │
│  │  2. Pseudonymize author/recipient/manager IDs        │   │
│  │     (HMAC-SHA256 with rotating salt — irreversible)  │   │
│  │  3. analyze_tone() — deterministic lexicon scoring:  │   │
│  │     aggression · anxiety · dismissiveness · positivity│   │
│  │  4. is_late_night() — flags burnout timing signal    │   │
│  │  5. Persist to PostgreSQL (no raw IDs stored)        │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Briefing Generation                                 │   │
│  │  fetch_recent_events() — rolling window (default 7d) │   │
│  │  compute_aggregate_signals():                        │   │
│  │    → psychological_safety_score                      │   │
│  │    → burnout_index (late-night ratio + anxiety avg)  │   │
│  │    → friction_index (top friction pairs by HH score) │   │
│  │    → silence_risk (authors going quiet)              │   │
│  │  severity: critical/high/medium/low/insufficient     │   │
│  │  Minimum sample gate — refuses to brief below        │   │
│  │  configured event threshold                          │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## 🤖 How It Works

1. **Ingest events** — POST communication events from Slack, Teams, Jira, Asana, GitHub, or manual entry
2. **Pseudonymize** — HMAC-SHA256 hash replaces every author/recipient ID on ingest. Raw IDs never touch the DB.
3. **Analyze tone** — Deterministic lexicon scoring (no LLM, no false precision) across 4 dimensions: aggression, dismissiveness, anxiety, positivity
4. **Compute aggregate signals** — Psychological safety score, burnout index, friction pairs, silence risk, late-night ratio
5. **Generate briefing** — Weekly `CultureBriefing` with severity rating, plain-English summary, and concrete recommendations
6. **Refuse on thin data** — If fewer than N events in the window, briefing explicitly states insufficient signal. No inferences drawn.

---

## 🧮 Tone Scoring (Deterministic, No LLM)

Scores are operational risk signals, not employee labels:

| Signal | Example Triggers | Weight |
|--------|-----------------|--------|
| `aggression_score` | "ridiculous", "fix this NOW", "incompetent", ALL CAPS | 42% of risk |
| `dismissiveness_score` | "not my problem", "just do it", "read the docs" | 30% of risk |
| `anxiety_score` | "fire", "disaster", "all night", "burned out", "weekend" | 20% of risk |
| `positivity` | "thanks", "good catch", "appreciate", "well done" | protective buffer |

---

## 💬 Sample Briefing Output

```json
{
  "team": "engineering",
  "psychological_safety_score": 0.51,
  "burnout_index": 0.38,
  "friction_index": 0.44,
  "severity": "high",
  "summary": "The engineering team shows elevated friction and anxiety signals over the past 7 days. Late-night message volume increased 22%. Two persistent friction pairs detected in code review threads.",
  "recommendations": [
    "Schedule a no-agenda team sync this week to surface blockers.",
    "Review code review culture — friction signals concentrated in PR threads.",
    "Check workload distribution — late-night volume suggests capacity issues.",
    "No individual should be identified or approached based on this aggregate signal."
  ]
}
```

---

## 🔒 Privacy-First Design (Hard Constraints)

| Rule | Implementation |
|------|---------------|
| No raw IDs stored | HMAC-SHA256 pseudonymization on ingest, irreversible |
| Aggregate outputs only | `CultureBriefing` contains no individual data |
| Minimum sample gate | Briefing refuses to infer from thin data |
| No clinical claims | Scores are "operational risk signals", not diagnoses |
| Silence risk is aggregate | Tracks team-level silence, not individual behaviour |
| Sources: public channels only | Only ingests from public/shared workplace channels |

---

## 📁 Folder Structure

```
culture-shield-agent/
├── app/
│   ├── main.py           # FastAPI app + routes
│   ├── service.py        # CultureShieldService (ingest + briefing)
│   ├── analyzers.py      # Deterministic tone analyzer + aggregate signals
│   ├── privacy.py        # HMAC pseudonymization
│   ├── schemas.py        # Pydantic models (Event, ToneScores, CultureBriefing)
│   ├── orm.py            # SQLAlchemy ORM models
│   ├── repository.py     # DB access layer
│   ├── db.py             # Async PostgreSQL setup
│   └── config.py         # Pydantic settings
├── tests/
│   └── test_analyzers.py
├── scripts/
│   └── sample_payload.json
├── .env.example
├── docker-compose.yml
└── Dockerfile
```

---

## ⚡ Quick Start

### 1. Clone & Configure
```bash
git clone <repo-url>
cd culture-shield-agent
cp .env.example .env
# Add DATABASE_URL + PSEUDONYM_SALT
```

### 2. Run with Docker
```bash
docker-compose up --build
```

### 3. Run Locally
```bash
pip install -e .
uvicorn app.main:app --reload
```

### 4. Ingest Events
```bash
curl -X POST http://localhost:8000/events/batch \
  -H "Content-Type: application/json" \
  -d @scripts/sample_payload.json
```

### 5. Generate Briefing
```bash
curl -X POST "http://localhost:8000/briefings?team=engineering&hours=168"
```

---

## 📡 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/events/batch` | Ingest up to 500 communication events |
| `POST` | `/briefings` | Generate aggregate culture briefing |
| `GET` | `/briefings` | List past briefings |
| `GET` | `/health` | Health check |

---

## ⚙️ Configuration

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `PSEUDONYM_SALT` | Secret salt for HMAC pseudonymization (keep private) |
| `MIN_EVENTS_FOR_BRIEFING` | Minimum events before briefing is issued (default: 30) |
| `LATE_NIGHT_START_HOUR` | Hour marking start of late-night window (default: 22) |
| `LATE_NIGHT_END_HOUR` | Hour marking end of late-night window (default: 6) |

---

## 🚀 Scaling Path

| Stage | Upgrade |
|-------|---------|
| **Now** | Manual event ingest + on-demand briefings |
| **HR team** | Slack webhook auto-ingest, weekly scheduled briefings |
| **Enterprise** | Teams/Jira/GitHub native connectors, manager dashboard, trend tracking |
| **Compliance** | SOC 2 audit trail, GDPR data deletion, legal review workflow |

---

## 📦 Built With

- **FastAPI** — REST API
- **Deterministic Lexicon Engine** — Tone scoring (no LLM, no false precision)
- **HMAC-SHA256** — Privacy-preserving pseudonymization
- **PostgreSQL + SQLAlchemy Async** — Event + briefing storage
- **Pydantic v2** — Strictly typed schemas + validation
- **structlog** — Structured logging
- **pytest** — Analyzer test coverage
- **Docker** — Reproducible deployment

---

*Day 21/27 — Built by Pranav | IIT Kharagpur · AI Automation Agency*