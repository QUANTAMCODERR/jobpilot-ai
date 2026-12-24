# JobPilot AI

**Your Personal Autonomous Job Hunting Assistant**

JobPilot AI is a full-stack AI-powered job-hunting platform built to automate repetitive job search workflows while enforcing strict human-in-the-loop control over every application submission.

- **Live Web App:** `https://jobpilot-ai-psi-ten.vercel.app`
- **Live API Docs:** `https://jobpilot-ai-api-tpbo.onrender.com/docs`
- **Developer Portfolio:** [Tushar Gujjanwar (`tushargujjanwar.com`)](https://tushargujjanwar.com)
- **Documentation:** [Architecture](docs/architecture/README.md) • [Deployment](docs/architecture/deployment.md) • [API Reference](docs/api/README.md) • [Database](docs/database/README.md) • [Agent Workflows](docs/agent-workflows/README.md)

---

## Core Capabilities

1. **Private Resume Storage & Parsing:** Upload PDF/DOCX resumes (validated via magic bytes, max 5 MB), store privately in Supabase Storage, extract text + PDF/DOCX hyperlinks (`mailto:`, LinkedIn, GitHub, Portfolio) via PyMuPDF / python-docx, and extract structured career profiles (via Gemini / Groq / section-aware heuristics) with full user editing.
2. **Multi-Source India & Remote Job Discovery:** Queries permitted public/official APIs independently (`google_search` via Serper for LinkedIn/Naukri/Indeed India, `adzuna`, `jobicy`, `remotive`, `remoteok`, `arbeitnow`) plus manual job import, deduplicates listings, filters expired/non-India-locked roles, and caps daily processing at 20 unique eligible jobs.
3. **Transparent Weighted Matching:** Calculates `M = 0.35S + 0.25E + 0.20R + 0.10Q + 0.10L` (honestly marking missing fields as unknown instead of assuming 100%) and recommends roles scoring **70%+**.
4. **Resume Studio & Cover Letters:** Generates ATS-friendly tailored resumes (exportable as selectable PDF via PyMuPDF) and personalized cover letters with strict code-level guardrails against fabricating unverified skills.
5. **Backend-Enforced Human Approval & Guided Queue:** Applications enter `pending_approval` and cannot be submitted (`403 Forbidden`) until explicitly approved by the user; duplicate submissions are blocked (`409 Conflict`), uncertain outcomes are marked `unverified`, and users can batch-prepare recommended roles and review them sequentially in a Guided 1-by-1 Queue.
6. **LangGraph 6-Agent Pipeline & Tracking:** Orchestrates 6 modular agents asynchronously via Redis/ARQ (with `BackgroundTasks` fallback), live execution logs, daily 9:00 AM IST automation, application tracking, and Dark/Light UI theme support.

---

## Technology Stack

- **Frontend:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui (Base Nova preset) — Vercel Hobby
- **Backend:** Python 3.12, FastAPI, asyncpg, PyJWT (JWKS + HS256) — Render Free Web Service
- **Database, Auth & Storage:** Supabase (PostgreSQL 17, Row Level Security, Supabase Auth, Private Storage)
- **AI & Orchestration:** LangGraph, Gemini (primary LLM), Groq (backup LLM), deterministic factual fallback
- **Parsing & Automation:** PyMuPDF, python-docx, Playwright (assisted inspection where permitted)
- **Background Jobs & DevOps:** Redis, ARQ, Docker, Docker Compose, Kubernetes (Kind/Minikube), GitHub Actions, Terraform (AWS S3 blueprint)

---

## Local Development Quickstart

### Prerequisites
- Git `2.46+`, Node.js `22+` (`npm 10+`), Python `3.12+`
- Supabase project (PostgreSQL + Auth + Private `resumes` bucket)

### 1. Environment Setup
- Copy variables for frontend into `frontend/.env.local`:
  ```env
  NEXT_PUBLIC_API_URL=http://localhost:8000
  NEXT_PUBLIC_SUPABASE_URL=https://your-project-id.supabase.co
  NEXT_PUBLIC_SUPABASE_ANON_KEY=your-supabase-publishable-or-anon-key
  ```
- Copy variables for backend into `backend/.env`:
  ```env
  APP_ENV=development
  APP_NAME=JobPilot AI API
  API_V1_PREFIX=/api/v1
  CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
  SUPABASE_URL=https://your-project-id.supabase.co
  SUPABASE_SERVICE_ROLE_KEY=your-service-role-or-secret-key
  DATABASE_URL=postgresql://postgres.your-ref:password@aws-region.pooler.supabase.com:5432/postgres
  GROQ_API_KEY=optional-groq-key
  GEMINI_API_KEY=optional-gemini-key
  SERPER_API_KEY=optional-serper-google-search-key
  ADZUNA_APP_ID=optional-adzuna-app-id
  ADZUNA_APP_KEY=optional-adzuna-app-key
  REDIS_URL=
  ENABLE_PLAYWRIGHT_PREP=false
  ```

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Docker Compose (Optional Local Containers)
```bash
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

---

## Development Roadmap & Status

- [x] **Module 1:** Repository Setup & Initial Architecture Docs
- [x] **Module 2:** Frontend Foundation (Next.js + Tailwind + shadcn/ui + Landing Page)
- [x] **Module 3:** Authentication (Supabase Auth & Protected Routes)
- [x] **Module 4:** FastAPI Foundation & JWKS JWT Verification
- [x] **Module 5:** Database Setup (asyncpg, Profiles Table, RLS & Profile APIs)
- [x] **Module 6:** Initial Deployment & Performance Checks
- [x] **Module 7:** Resume Upload, Private Storage & PDF/DOCX Parsing
- [x] **Module 8:** Job Discovery & Weighted AI Matching Engine
- [x] **Module 9:** Resume Studio, ATS PDF Export & Cover Letter Generator
- [x] **Module 10:** Application Prep, Backend-Enforced Approval & Tracker
- [x] **Module 11:** LangGraph 6-Agent Pipeline, ARQ/Redis Workers & Daily Automation
- [x] **Module 12:** Docker, Local Kubernetes (Kind/Minikube), Terraform Blueprint & CI/CD

---

## Module-by-Module Detailed Step-by-Step Implementation Guide

### Module 1: Repository Setup & Architecture Baseline
- **Objective:** Establish a clean, recruiter-ready monorepo structure with strict secret hygiene.
- **Step-by-Step Implementation:**
  1. Verified local toolchain (`Git`, `Node.js`, `npm`, `Python 3.12`).
  2. Created the monorepo layout (`frontend/`, `backend/`, `infrastructure/`, `docs/`, `scripts/`, `.github/workflows/`).
  3. Added root `.gitignore` (blocking `.env`, `.env.local`, `.venv/`, `node_modules/`, `.next/`, private uploads/resumes), `.env.example` (safe placeholder template), and `.editorconfig`.
  4. Documented the initial modular monolith architecture in `docs/architecture/README.md` and `README.md`.
  5. Initialized Git on `main` and pushed the initial commit (`c0eab77`).

### Module 2: Frontend Foundation & Responsive Landing Page
- **Objective:** Build a fast, statically prerendered public landing page with zero backend API dependency.
- **Step-by-Step Implementation:**
  1. Initialized Next.js 16 (App Router, TypeScript, Tailwind CSS v4, Turbopack) inside `frontend/`.
  2. Configured `shadcn/ui` (`base-nova` preset, `lucide-react` icons, `components.json`, `lib/utils.ts`).
  3. Added global App Router states: `app/layout.tsx`, `app/loading.tsx`, `app/error.tsx`, and `app/not-found.tsx`.
  4. Built modular static landing components (`components/layout/Navbar.tsx`, `Footer.tsx`, `components/landing/HeroSection.tsx`, `FeaturesSection.tsx`, `AgentsSection.tsx`, `SafetySection.tsx`, and `CreatorSection.tsx` featuring developer portfolio details).
- **Verification:**
  ```bash
  cd frontend
  npx next typegen && npx tsc --noEmit && npm run lint && npm run build
  ```

### Module 3: Supabase Authentication & Protected Workspace
- **Objective:** Integrate Email/Password authentication and protect all application routes using Next.js 16 `proxy.ts`.
- **Step-by-Step Implementation:**
  1. Created Supabase project (`jobpilot-ai`) and configured Email/Password authentication.
  2. Installed `@supabase/supabase-js` and `@supabase/ssr`.
  3. Built browser client (`lib/supabase/client.ts`), server client (`lib/supabase/server.ts`), and session refresh helper (`lib/supabase/session.ts`).
  4. Configured Next.js 16 `proxy.ts` (`export async function proxy(...)`) to protect `/dashboard`, `/resume`, `/jobs`, `/recommended`, `/resume-studio`, `/applications`, `/approvals`, `/agent-activity`, and `/settings` while bypassing `/` so the public landing page stays 100% static.
  5. Implemented `/login` (`LoginForm.tsx`), `/signup` (`SignupForm.tsx`), `LogoutButton.tsx`, and protected `/dashboard` wrapped in `<Suspense>` + `await connection()` for `cacheComponents: true` compatibility.

### Module 4: FastAPI Foundation & JWKS JWT Verification
- **Objective:** Establish a modular FastAPI backend with cached configuration, CORS, API versioning, and Supabase JWT validation.
- **Step-by-Step Implementation:**
  1. Created Python 3.12 virtual environment (`backend/.venv`) and pinned dependencies in `backend/requirements.txt`.
  2. Implemented cached settings (`app/core/config.py` using `pydantic-settings` + `@lru_cache`) and structured logging (`app/core/logging.py`).
  3. Implemented JWT verification (`app/core/security.py`) supporting both Supabase asymmetric JWKS keys (`PyJWKClient` cached for 1 hour) and HS256 fallback, validating `exp`, `aud="authenticated"`, and `iss`.
  4. Created `app/main.py` with `CORSMiddleware` and `/api/v1` router (`GET /health`, `GET /api/v1/health`, `GET /api/v1/auth/me`).
  5. Configured `backend/pyproject.toml` (`pythonpath = ["."]`) and unit tests in `tests/test_health_and_auth.py`.

### Module 5: PostgreSQL Database, `asyncpg` Pool & Profile Management
- **Objective:** Connect Supabase PostgreSQL directly with `asyncpg`, enforce Row Level Security (RLS), and implement `/api/v1/profile`.
- **Step-by-Step Implementation:**
  1. Created `backend/app/database/migrations/001_create_profiles.sql` defining `public.profiles` (`REFERENCES auth.users(id) ON DELETE CASCADE`), `updated_at` trigger, and 4 RLS policies (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) scoped to `(SELECT auth.uid()) = id`.
  2. Built `app/database/pool.py` using `asyncpg.create_pool` with `ssl="require"` and `statement_cache_size=0` for Supabase IPv4 Session Pooler compatibility.
  3. Built `ProfileRepository` (`app/repositories/profile_repository.py`) with strict `WHERE id = $1` ownership scoping and mass-assignment protection.
  4. Exposed `GET /api/v1/profile` and `PUT /api/v1/profile` (`app/api/v1/endpoints/profile.py`), tested ownership isolation in `tests/test_profile.py`, and connected `frontend/components/dashboard/ProfileCard.tsx`.

### Module 6: Initial Cloud Deployment & Performance Baseline
- **Objective:** Deploy live on a ₹0 free-tier stack, verify production auth/CORS, and measure response latency.
- **Step-by-Step Implementation:**
  1. Deployed FastAPI backend to **Render Free Web Service** (Frankfurt `eu-central-1` colocated with Supabase DB, Health Check Path: `/health`).
  2. Deployed Next.js frontend to **Vercel Hobby** (Root Directory: `frontend`, `NEXT_PUBLIC_API_URL` configured as `Config` and baked via clean build).
  3. Aligned Render `CORS_ORIGINS` and Supabase Auth `Site URL` / `Redirect URLs` to `https://jobpilot-ai-psi-ten.vercel.app`.
  4. Documented measured baseline metrics (Vercel `/` first-hit ~1.21s, Render warm `/api/v1/health` ~0.43s) and free-tier sleep/pause limits in `docs/architecture/deployment.md`.

### Module 7: Private Resume Storage, PDF/DOCX Parsing & Structured Extraction
- **Objective:** Securely upload resumes, parse raw text + hyperlinks, extract editable career profiles, and protect private files.
- **Step-by-Step Implementation:**
  1. Created a **private** `resumes` bucket in Supabase Storage (public access disabled).
  2. Ran `backend/app/database/migrations/002_create_resumes_and_career_profiles.sql` creating `resumes`, `career_profiles`, `resume_skills`, `resume_experience`, `resume_projects`, and `resume_education` with RLS.
  3. Built `SupabaseStorageService` (`app/services/storage_service.py`) for private uploads, 60-second signed download URLs, and deletions using `SUPABASE_SERVICE_ROLE_KEY` strictly on the backend.
  4. Built `resume_parser.py` validating extensions, 5 MB limit, and file magic bytes (`%PDF-`, `PK\x03\x04`), extracting selectable text via `PyMuPDF` / `python-docx`, plus extracting PDF link annotations (`page.get_links()`) and DOCX hyperlink relationships.
  5. Built `resume_extractor.py` supporting Gemini primary, Groq backup, and section-aware deterministic heuristic extraction for contact details, links, skills, experience/internships, projects, education, and certifications.
  6. Exposed `/api/v1/resumes/*` endpoints (`tests/test_resumes.py`) and built `frontend/app/resume/page.tsx` (`ResumeManager.tsx`).

### Module 8: Job Discovery & Weighted AI Matching Engine
- **Objective:** Discover up to 20 unique India/Remote roles per run from permitted sources and score relevance transparently.
- **Step-by-Step Implementation:**
  1. Ran `003_create_jobs_and_matches.sql` and `007_add_job_sources.sql` creating `job_sources`, `search_runs`, `jobs`, `job_skills`, and `job_matches` with RLS and deduplication keys (`dedupe_key`).
  2. Implemented independent, failure-isolated adapters in `app/integrations/job_sources/`:
     - `google_search.py` (Serper Google Search integration for publicly indexed LinkedIn, Naukri, Indeed, and Wellfound India listings)
     - `adzuna.py` (optional official Adzuna India API)
     - `jobicy.py` & `remoteok.py` (public keyless remote feeds)
     - `remotive.py` & `arbeitnow.py` (public feeds)
  3. Upgraded `normalizer.py` to strip HTML, validate HTTP/HTTPS URLs, ignore negative JD sections (e.g., `"NOT YOUR TECH STACK?"`), filter region-locked non-India listings, extract skills/experience, and prioritize India/user-city jobs first.
  4. Implemented `matching_service.py` computing `M = 0.35S + 0.25E + 0.20R + 0.10Q + 0.10L`, treating missing data honestly as unknown, and marking `>= 70%` as recommended.
  5. Exposed `/api/v1/jobs/*` & `/api/v1/matches/*` (`tests/test_jobs_and_matching.py`) and built `/jobs`, `/recommended`, and `/jobs/[id]` (`JobsExplorer.tsx`, `JobDetailView.tsx`).

### Module 9: Resume Studio, Cover Letters & ATS PDF Export
- **Objective:** Tailor factual ATS resumes and personalized cover letters per job description without fabricating candidate history.
- **Step-by-Step Implementation:**
  1. Ran `004_create_tailored_materials.sql` creating `tailored_resumes` and `cover_letters` with RLS.
  2. Built `resume_studio_service.py` prioritizing verified matching skills/projects/experience (with Gemini / Groq / deterministic fallback and strict code-level skill filtering) plus selectable ATS PDF generation (`build_ats_resume_pdf` via `PyMuPDF`).
  3. Exposed `/api/v1/studio/jobs/{job_id}/*` (`tests/test_resume_studio.py`) and built `/resume-studio` (`ResumeStudioWorkspace.tsx`).

### Module 10: Application Prep, Backend-Enforced Approval & Tracker
- **Objective:** Prepare applications, enforce explicit user approval on the backend, prevent duplicates, and track outcomes.
- **Step-by-Step Implementation:**
  1. Ran `005_create_applications_and_approvals.sql` creating `applications` (`UNIQUE(user_id, job_id)`), `application_approvals`, and `application_events` with RLS.
  2. Built `playwright_prep_service.py` to optionally inspect open application forms while immediately halting if login, OTP, or CAPTCHA protections are detected.
  3. Enforced strict backend authorization in `ApplicationRepository`: submitting an unapproved application (or sneaking via tracker `PATCH`) raises **`403 Forbidden`**, duplicate submissions raise **`409 Conflict`**, and uncertain outcomes record **`unverified`** instead of retrying blindly.
  4. Added `POST /api/v1/applications/prepare-batch` (`tests/test_applications_and_approvals.py`) and built `/approvals` (featuring both **Guided 1-by-1 Queue** with Copy Cover Letter + Download ATS PDF + Approve & Open Apply Page, and **All Cards View**) and `/applications` (`ApplicationTracker.tsx`).

### Module 11: LangGraph 6-Agent Pipeline, Workers & Daily Automation
- **Objective:** Orchestrate all 6 agents asynchronously without blocking HTTP requests and support daily 9:00 AM IST automation.
- **Step-by-Step Implementation:**
  1. Ran `006_create_agent_tables.sql` creating `agent_tasks`, `agent_execution_logs`, `agent_checkpoints`, and `notifications` with RLS.
  2. Implemented 6 modular agents in `app/agents/`: `resume_agent`, `job_search_agent`, `matching_agent`, `resume_studio_agent`, `application_agent`, and `tracking_agent`.
  3. Wired them via LangGraph `StateGraph` (`app/workflows/daily_pipeline.py`) with conditional pause and empty-recommendation routing.
  4. Built `app/workers/worker.py` (`ARQ + Redis` with `BackgroundTasks` fallback) so `POST /api/v1/agents/run` returns `202 Accepted` immediately with PostgreSQL as the task source of truth.
  5. Exposed `/api/v1/agents/*`, `/api/v1/dashboard/*`, and `/api/v1/automation/*` (`tests/test_agents_and_workflow.py`), added `.github/workflows/daily-automation.yml` (`30 3 * * *` UTC = 9:00 AM IST), and built `/agent-activity` and `/settings`.

### Module 12: Containerization, Local Kubernetes, Terraform Blueprint, CI/CD & Polish
- **Objective:** Package the platform with ₹0 DevOps infrastructure, automated CI checks, complete documentation, and UX polish.
- **Step-by-Step Implementation:**
  1. Created `backend/.dockerignore`, `frontend/.dockerignore`, `infrastructure/docker/backend.Dockerfile`, `frontend.Dockerfile`, and `docker-compose.yml` (`redis`, `backend`, `worker`, `frontend`).
  2. Created local Kind/Minikube Kubernetes manifests (`infrastructure/kubernetes/`) with health probes, resource limits, ConfigMap, and Secret template (avoiding paid AWS EKS).
  3. Added a non-billable Terraform AWS private S3 + least-privilege IAM blueprint (`infrastructure/terraform/`, `infrastructure/aws/README.md`).
  4. Configured `.github/workflows/ci.yml` verifying Backend Pytest (`26/26` tests), Frontend (`next typegen`, `tsc`, `eslint`, `next build`), and Docker image builds on every push.
  5. Completed `docs/api/README.md`, `docs/database/README.md`, `docs/agent-workflows/README.md`, and added a zero-flicker Dark/Light mode toggle (`components/theme/ThemeToggle.tsx`).

---

## Verification Commands

```bash
# Backend automated test suite (26 tests)
cd backend
pytest -v

# Frontend typegen, typecheck, lint & production build
cd frontend
npx next typegen && npx tsc --noEmit && npm run lint && npm run build
```