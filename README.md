# JobPilot AI

**Your Personal Autonomous Job Hunting Assistant**

JobPilot AI is a full-stack AI-powered job-hunting platform built to automate repetitive job search workflows while enforcing strict human-in-the-loop control over every application submission.

- **Live Web App:** `https://jobpilot-ai-psi-ten.vercel.app`
- **Live API Docs:** `https://jobpilot-ai-api-tpbo.onrender.com/docs`
- **Documentation:** [Architecture](docs/architecture/README.md) • [Deployment](docs/architecture/deployment.md) • [API Reference](docs/api/README.md) • [Database](docs/database/README.md) • [Agent Workflows](docs/agent-workflows/README.md)

---

## Core Capabilities

1. **Private Resume Storage & Parsing:** Upload PDF/DOCX resumes (validated via magic bytes), store privately in Supabase Storage, extract text via PyMuPDF / python-docx, and edit structured career profiles.
2. **Multi-Source Job Discovery:** Queries permitted public/official APIs independently (Remotive, Arbeitnow, optional Adzuna India) plus manual job import, deduplicates listings, and caps daily processing at 20 unique eligible jobs.
3. **Transparent Weighted Matching:** Calculates `M = 0.35S + 0.25E + 0.20R + 0.10Q + 0.10L` (honestly marking missing fields as unknown) and recommends roles scoring **70%+**.
4. **Resume Studio & Cover Letters:** Generates ATS-friendly tailored resumes (exportable as PDF), personalized cover letters, and prevents fabricating unverified skills.
5. **Backend-Enforced Human Approval:** Applications enter `pending_approval` and cannot be submitted (`403 Forbidden`) until explicitly approved by the user; duplicate submissions are blocked (`409 Conflict`) and uncertain outcomes are marked `unverified`.
6. **LangGraph 6-Agent Pipeline & Tracking:** Orchestrates 6 modular agents asynchronously via Redis/ARQ (with `BackgroundTasks` fallback), live execution logs, daily 9:00 AM IST automation, and application tracking.

---

## Technology Stack

- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS, shadcn/ui (Vercel Hobby)
- **Backend:** Python 3.12, FastAPI, asyncpg, PyJWT (JWKS) (Render Free Web Service)
- **Database, Auth & Storage:** Supabase (PostgreSQL 17, RLS, Supabase Auth, Private Storage)
- **AI & Orchestration:** LangGraph, Gemini (primary LLM), Groq (backup LLM), deterministic factual fallback
- **Parsing & Automation:** PyMuPDF, python-docx, Playwright (assisted inspection where permitted)
- **Background Jobs & DevOps:** Redis, ARQ, Docker, Docker Compose, Kubernetes (Kind/Minikube), GitHub Actions, Terraform (AWS S3 blueprint)

---

## Local Development Quickstart

### Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Docker Compose (Optional Local Containers)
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