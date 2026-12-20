# JobPilot AI

**Your Personal Autonomous Job Hunting Assistant**

JobPilot AI is an AI-powered job-hunting platform built to automate repetitive job search workflows while keeping the user in strict control of every application submission.

---

## Project Vision

A user uploads their resume, and JobPilot AI:
1. Analyzes the resume and extracts a structured career profile.
2. Discovers relevant jobs from supported sources.
3. Filters duplicates, expired listings, and irrelevant roles.
4. Calculates a weighted job-match score (minimum threshold: 70%).
5. Generates tailored, ATS-friendly resumes and cover letters without fabricating experience.
6. Prepares applications and displays a full preview.
7. **Submits applications only after explicit user approval** (enforced on the backend).
8. Tracks application statuses and provides daily job-search summaries.

---

## Core Engineering Principles

- **Human-in-the-Loop Approval:** No job application is submitted without explicit user authorization.
- **Factual Integrity:** Never fabricates candidate skills, experience, or achievements.
- **Platform Compliance:** Respects platform terms and technical restrictions; never bypasses CAPTCHAs, OTPs, or anti-bot protections.
- **Modular Monolith First:** Six logically separated AI agents orchestrated via LangGraph inside a clean modular backend.
- **Asynchronous Processing:** Long-running AI workflows run in background workers (Redis + ARQ) with PostgreSQL as the source of truth for task state.
- **Free-First Architecture:** Designed around free-tier cloud services and local Kubernetes (Kind/Minikube) to avoid unexpected billing.

---

## Technology Stack

- **Frontend:** Next.js, TypeScript, Tailwind CSS, shadcn/ui
- **Backend:** Python, FastAPI, asyncpg
- **Database, Auth & Storage:** Supabase (PostgreSQL + pgvector, Supabase Auth, Private Storage)
- **AI & Orchestration:** LangGraph, Gemini (primary LLM), Groq (backup LLM)
- **Resume Parsing:** PyMuPDF, python-docx
- **Background Jobs & Automation:** Redis, ARQ, Playwright
- **DevOps & Infrastructure:** Docker, Docker Compose, Kubernetes (Kind/Minikube), GitHub Actions, Terraform, AWS fundamentals

---

## Repository Structure

```text
jobpilot-ai/
├── frontend/            # Next.js TypeScript web application (planned in Module 2)
├── backend/             # FastAPI modular monolith & LangGraph agents (planned in Module 4+)
├── infrastructure/      # Docker, Kubernetes, Terraform, and AWS configs
├── docs/                # Architecture, API, database, and agent workflow docs
├── scripts/             # Utility and automation scripts
├── .github/workflows/   # CI/CD pipelines
├── .env.example         # Environment variables template
├── .editorconfig        # Editor formatting rules
└── .gitignore           # Git ignore rules