# ATS — Applicant Tracking System: Project Schema

> **Stack**: Python 3 · Flask · MySQL · spaCy · scikit-learn · Tailwind CSS (CDN)
> **Purpose**: Upload CVs (PDF/DOCX), extract skills/experience/education via NLP, post job descriptions, and rank candidates by match score.

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        BROWSER (Client)                            │
│  login.html · dashboard.html · upload_cv.html · job_posting.html   │
│  candidates.html · analysis.html                                   │
│  Rendering: Jinja2 templates + Tailwind CSS (CDN)                  │
└───────────────────────────┬─────────────────────────────────────────┘
                            │ HTTP (GET/POST)
┌───────────────────────────▼─────────────────────────────────────────┐
│                     FLASK APPLICATION (app.py)                      │
│                                                                     │
│  Routes                          Config                             │
│  ─────                           ──────                             │
│  GET  /              → redirect  secret_key (hardcoded)             │
│  GET/POST /login     → auth      UPLOAD_FOLDER = ./uploads          │
│  GET  /logout        → clear     MAX_CONTENT_LENGTH = 16 MB         │
│  GET  /dashboard     → stats     ALLOWED_EXTENSIONS = {pdf, docx}   │
│  GET/POST /upload    → cv flow                                      │
│  GET/POST /jobs      → job CRUD                                     │
│  POST /jobs/delete/N → delete                                       │
│  GET  /candidates    → list/rank                                    │
│  POST /candidates/delete/N                                          │
│  GET  /analysis/N    → detail                                       │
│  POST /api/rescore   → JSON API                                     │
├─────────────────────────┬───────────────────────────────────────────┤
│                         │                                           │
│  ┌──────────────────────▼──────────────────────┐                    │
│  │       NLP PROCESSOR (nlp_processor.py)      │                    │
│  │                                             │                    │
│  │  Text Extraction   Skills Extraction        │                    │
│  │  ───────────────   ─────────────────        │                    │
│  │  PDF → pdfminer    Section parsing          │                    │
│  │  DOCX → python-docx  spaCy noun phrases     │                    │
│  │                                             │                    │
│  │  Experience         Education               │                    │
│  │  ──────────         ─────────               │                    │
│  │  Regex patterns     Degree regex            │                    │
│  │  Date range calc    spaCy NER (ORG)         │                    │
│  │                                             │                    │
│  │  Scoring Engine                             │                    │
│  │  ──────────────                             │                    │
│  │  Skill match  (weight 0.7)                  │                    │
│  │  TF-IDF cosine (weight 0.3)                 │                    │
│  │  Combined score = 0.7×skill + 0.3×tfidf     │                    │
│  └─────────────────────────────────────────────┘                    │
│                                                                     │
│  ┌─────────────────────────────────────────────┐                    │
│  │       DATABASE LAYER (database.py)          │                    │
│  │                                             │                    │
│  │  Connection: mysql-connector-python         │                    │
│  │  Pattern:    connection-per-query           │                    │
│  │  Queries:    parameterized (%s placeholders)│                    │
│  │  Functions:  27+ CRUD operations            │                    │
│  └──────────────────┬──────────────────────────┘                    │
└─────────────────────┼───────────────────────────────────────────────┘
                      │
┌─────────────────────▼──────────────────────────┐
│             MySQL Server (cv_analyzer)          │
│  ┌─────────┐ ┌────────────┐ ┌────────────────┐ │
│  │  users  │ │ candidates │ │job_descriptions│ │
│  └─────────┘ └──────┬─────┘ └───────┬────────┘ │
│                     │               │           │
│               ┌─────▼───────────────▼──┐        │
│               │   candidate_scores     │        │
│               └────────────────────────┘        │
└─────────────────────────────────────────────────┘
```

---

## 2. File Structure

```
ATS/
├── app.py                    # Flask application — all routes & config (356 lines)
├── database.py               # MySQL CRUD layer — 27+ functions (387 lines)
├── nlp_processor.py          # NLP engine — extraction & scoring (~640 lines)
├── schema.sql                # Database DDL + seed admin user (55 lines)
├── requirements.txt          # 8 Python dependencies (unpinned)
│
├── templates/                # Jinja2 HTML templates (Tailwind CSS)
│   ├── login.html            # Auth page — animated gradient, flash messages
│   ├── dashboard.html        # Stats cards — candidates, jobs, top matches
│   ├── upload_cv.html        # Drag-and-drop CV upload form
│   ├── job_posting.html      # Job CRUD — form + job cards with skill tags
│   ├── candidates.html       # Candidate table + ranked list per job
│   └── analysis.html         # Detailed candidate analysis with score bars
│
├── static/                   # Static assets (currently empty)
│
├── uploads/                  # Uploaded CV files (PDF/DOCX)
│   └── *.pdf / *.docx
│
└── .venv/                    # Python virtual environment
```

---

## 3. Database Schema (ER Diagram)

```
┌──────────────────────────────┐
│            users             │
├──────────────────────────────┤
│ id          INT    PK AUTO   │
│ name        VARCHAR(100) NN  │
│ email       VARCHAR(150) UQ  │
│ password    VARCHAR(255) NN  │
│ role        VARCHAR(50)      │
│             DEFAULT recruiter│
│ created_at  TIMESTAMP        │
└──────────────────────────────┘

┌──────────────────────────────┐       ┌──────────────────────────────┐
│         candidates           │       │      job_descriptions        │
├──────────────────────────────┤       ├──────────────────────────────┤
│ id          INT    PK AUTO   │       │ id          INT    PK AUTO   │
│ name        VARCHAR(150) NN  │       │ job_title   VARCHAR(200) NN  │
│ email       VARCHAR(150)     │       │ required_skills TEXT    NN   │
│ cv_file     VARCHAR(255) NN  │       │ description TEXT             │
│ extracted_skills TEXT        │       │ created_at  TIMESTAMP        │
│ experience_years FLOAT       │       └──────────┬───────────────────┘
│ education   TEXT             │                  │
│ created_at  TIMESTAMP        │                  │
└──────────┬───────────────────┘                  │
           │                                      │
           │  1:N                           N:1   │
           │     ┌────────────────────────┐       │
           └─────┤   candidate_scores    ├───────┘
                 ├────────────────────────┤
                 │ id           INT PK    │
                 │ candidate_id INT FK NN │ → candidates.id  (CASCADE)
                 │ job_id       INT FK NN │ → job_descriptions.id (CASCADE)
                 │ score        FLOAT     │
                 │ ranking      INT       │
                 └────────────────────────┘
```

### Relationships

| Relationship | Type | FK Constraint |
|---|---|---|
| `candidates` → `candidate_scores` | One-to-Many | `candidate_id` ON DELETE CASCADE |
| `job_descriptions` → `candidate_scores` | One-to-Many | `job_id` ON DELETE CASCADE |
| `users` (standalone) | No FK | Auth only, no joins to other tables |

### Current Data Model Notes

- **`extracted_skills`** and **`required_skills`** are stored as comma-separated TEXT (denormalized). A normalized design would use junction tables (`candidate_skills`, `job_skills`).
- **`candidate_scores.ranking`** is computed and stored (denormalized). Recalculated via `update_rankings()` after each score insert/update.
- **`users.password`** is stored in plaintext — no hashing applied.
- No indexes beyond primary keys and the `email` UNIQUE constraint.

---

## 4. Module Breakdown

### 4.1 `app.py` — Flask Application

| Route | Method | Auth | Description |
|---|---|---|---|
| `/` | GET | No | Redirect to `/dashboard` or `/login` |
| `/login` | GET, POST | No | Email/password authentication → session |
| `/logout` | GET | No | Clear session → redirect |
| `/dashboard` | GET | Yes | Stats: total candidates, jobs, top 5 scores |
| `/upload` | GET, POST | Yes | Upload CV → NLP pipeline → score all jobs |
| `/jobs` | GET, POST | Yes | List jobs / Create new job → score all candidates |
| `/jobs/delete/<id>` | POST | Yes | Delete job (cascade deletes scores) |
| `/candidates` | GET | Yes | List all candidates + ranked list for selected job |
| `/candidates/delete/<id>` | POST | Yes | Delete candidate + remove uploaded file |
| `/analysis/<id>` | GET | Yes | Detailed candidate view: skills, scores, matched/missing |
| `/api/rescore` | POST | Yes | JSON API: rescore all candidates against all jobs |

**Auth pattern**: Each protected route checks `session["user_id"]` inline (no decorator).

### 4.2 `database.py` — Data Access Layer

| Function | Returns | Description |
|---|---|---|
| `get_connection()` | `Connection\|None` | Opens new MySQL connection per call |
| `init_db()` | `bool` | Creates database, tables, and default admin |
| `authenticate_user(email, pw)` | `dict\|None` | Plaintext password match |
| `insert_candidate(...)` | `int\|None` | Insert + return `lastrowid` |
| `get_all_candidates()` | `list[dict]` | All candidates, newest first |
| `get_candidate_by_id(id)` | `dict\|None` | Single candidate lookup |
| `get_total_candidates()` | `int` | COUNT(*) |
| `insert_job(title, skills, desc)` | `int\|None` | Insert + return `lastrowid` |
| `get_all_jobs()` | `list[dict]` | All jobs, newest first |
| `get_job_by_id(id)` | `dict\|None` | Single job lookup |
| `get_total_jobs()` | `int` | COUNT(*) |
| `insert_or_update_score(cid, jid, score)` | `None` | Upsert score record |
| `update_rankings(job_id)` | `None` | Recalc ranking column per job |
| `get_scores_for_job(job_id)` | `list[dict]` | Scores + candidate info, DESC |
| `get_top_candidates(limit)` | `list[dict]` | Top scores across all jobs |
| `get_scores_for_candidate(cid)` | `list[dict]` | All scores for one candidate |
| `delete_candidate(id)` | `bool` | DELETE (cascade) |
| `delete_job(id)` | `bool` | DELETE (cascade) |

### 4.3 `nlp_processor.py` — NLP & Scoring Engine

| Function | Input | Output | Description |
|---|---|---|---|
| **Text Extraction** ||||
| `extract_text(path)` | file path | `str` | Dispatch to PDF/DOCX extractor |
| `extract_text_from_pdf(path)` | file path | `str` | pdfminer.six extraction |
| `extract_text_from_docx(path)` | file path | `str` | python-docx extraction |
| `clean_extracted_text(text)` | raw text | `str` | Fix line breaks, collapse whitespace |
| **Skills** ||||
| `extract_skills(text)` | CV text | `list[str]` | Section parse + spaCy noun phrases |
| `_find_skills_section(text)` | CV text | `str` | Locate Skills/Competencies heading |
| `_extract_items_from_section(text)` | section | `list[str]` | Parse bullets, commas, pipes |
| `_extract_noun_phrases(text)` | CV text | `list[str]` | spaCy noun chunks, filtered |
| **Experience** ||||
| `extract_experience(text)` | CV text | `float` | Max of explicit mentions + date ranges |
| `_parse_month_year(m, y)` | strings | `tuple\|None` | Convert "Jan" + "2024" to (2024, 1) |
| **Education** ||||
| `extract_education(text)` | CV text | `str` | Degree + institution (semicolon-separated) |
| `_find_education_section(text)` | CV text | `str` | Locate Education heading |
| **Name & Email** ||||
| `extract_name(text)` | CV text | `str` | spaCy PERSON entity from first 500 chars |
| **Scoring** ||||
| `calculate_skill_match_score(cand, req, text)` | skills + text | `float 0-1` | Matched / required |
| `calculate_tfidf_similarity(cv, jd)` | texts | `float 0-1` | Cosine similarity |
| `calculate_combined_score(...)` | all params | `dict` | 0.7×skill + 0.3×tfidf |
| `get_matching_skills(cand, req, text)` | skills + text | `dict` | matched, missing, extra sets |
| `_skill_found_in_text(skill, text)` | skill, text | `bool` | Smart compound skill matching |
| **Pipeline** ||||
| `process_cv(path)` | file path | `dict` | Full extraction: name, email, skills, exp, edu |

---

## 5. Data Flow

### 5.1 CV Upload Flow

```
Recruiter uploads PDF/DOCX
        │
        ▼
  Flask validates extension + size (≤16 MB)
        │
        ▼
  File saved to uploads/ with unique timestamp filename
        │
        ▼
  nlp_processor.process_cv(file_path)
  ├── extract_text()        → raw text from PDF/DOCX
  ├── extract_name()        → spaCy NER (PERSON) from first 500 chars
  ├── extract_skills()      → section parse + spaCy noun phrases
  ├── extract_experience()  → regex patterns + date range calculation
  ├── extract_education()   → degree regex + spaCy NER (ORG)
  └── regex email match     → email from text
        │
        ▼
  database.insert_candidate(name, email, cv_file, skills, exp, edu)
        │
        ▼
  For EACH existing job:
  ├── calculate_combined_score(candidate_skills, job_skills, cv_text, job_desc)
  │   ├── Skill match score × 0.7
  │   └── TF-IDF cosine    × 0.3
  ├── insert_or_update_score(candidate_id, job_id, combined_score)
  └── update_rankings(job_id)  → recalc ranking column
        │
        ▼
  Flash success → redirect to /upload
```

### 5.2 Job Posting Flow

```
Recruiter creates job (title + required_skills + description)
        │
        ▼
  database.insert_job(title, skills, desc)
        │
        ▼
  For EACH existing candidate:
  ├── Read CV text from uploads/ (if file exists)
  ├── calculate_combined_score(...)
  ├── insert_or_update_score(candidate_id, job_id, score)
  └── update_rankings(job_id)
        │
        ▼
  Flash success → redirect to /jobs
```

### 5.3 Scoring Algorithm

```
Combined Score = (0.7 × Skill Match) + (0.3 × TF-IDF Similarity)

Skill Match = matched_skills / total_required_skills
  • Check 1: extracted skill ∈ required skills (case-insensitive)
  • Check 2: skill found in raw CV text (compound splitting on & / and)
  • Check 3: core word match after removing suffixes (basics, procedures, etc.)

TF-IDF Similarity = cosine_similarity(tfidf(cv_text), tfidf(job_description))
  • Vectorizer: scikit-learn TfidfVectorizer with English stop words
  • Created fresh per call (not cached)
```

---

## 6. Dependencies

| Package | Purpose | Used By |
|---|---|---|
| `flask` | Web framework, routing, templates, sessions | app.py |
| `spacy` (en_core_web_sm) | NER, noun-phrase extraction | nlp_processor.py |
| `scikit-learn` | TfidfVectorizer, cosine_similarity | nlp_processor.py |
| `pdfminer.six` | PDF text extraction | nlp_processor.py |
| `python-docx` | DOCX text extraction | nlp_processor.py |
| `mysql-connector-python` | MySQL database driver | database.py |
| `nltk` | **Listed but unused** | — |
| `pandas` | **Listed but unused** | — |

---

## 7. Frontend (Templates)

| Template | Route | Key Features |
|---|---|---|
| `login.html` | `/login` | Animated gradient, email/password form, flash messages |
| `dashboard.html` | `/dashboard` | 4 stat cards, nav bar, top candidates preview |
| `upload_cv.html` | `/upload` | Drag-and-drop upload, file preview, "How it works" steps |
| `job_posting.html` | `/jobs` | Two-column: form + job card list with skill tags |
| `candidates.html` | `/candidates` | All candidates table + ranked table per selected job |
| `analysis.html` | `/analysis/<id>` | Profile card, skills, score bars, matched/missing/extra |

**UI framework**: Tailwind CSS loaded via CDN. No build step. Custom CSS animations inline.

---

## 8. Known Issues & Modernization Opportunities

| Area | Issue | Modern Standard |
|---|---|---|
| **Security** | Plaintext passwords | bcrypt / argon2 hashing |
| **Security** | Hardcoded secret key | Environment variable (`python-dotenv`) |
| **Security** | No CSRF protection | Flask-WTF CSRF tokens |
| **Security** | Default admin credentials in code | First-run setup flow |
| **Database** | Connection-per-query | Connection pooling (`mysql.connector.pooling`) |
| **Database** | Skills as comma-separated TEXT | Normalized junction tables |
| **Database** | No indexes on query columns | Add indexes on email, created_at, FK columns |
| **Architecture** | Monolithic route file | Blueprints + service layer |
| **Architecture** | Inline session checks | `@login_required` decorator |
| **Code Quality** | No type hints | Full typing with `mypy` |
| **Code Quality** | No logging | `logging` module, structured logs |
| **Code Quality** | No tests | `pytest` test suite |
| **Dependencies** | Unpinned versions | `requirements.txt` with pinned versions |
| **Dependencies** | Unused packages (nltk, pandas) | Remove from requirements |
| **Frontend** | CDN-only Tailwind | Local build or Tailwind CLI |
| **Frontend** | No pagination | Server-side pagination with LIMIT/OFFSET |
| **API** | No input validation | Flask-Marshmallow / Pydantic schemas |
| **NLP** | TF-IDF vectorizer created per call | Cache or singleton pattern |
| **NLP** | 8000-char limit (magic number) | Named constant, configurable |
