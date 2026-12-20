```markdown
# JobPilot AI — System Architecture (Initial Design)

> **Status:** Initial architecture baseline established in Module 1. Components described below will be implemented incrementally module by module.

---

## 1. Architecture Style

JobPilot AI follows a **Modular Monolith** architecture. Instead of prematurely splitting into microservices, the frontend, FastAPI backend, and six AI agents are cleanly separated by module boundaries.

---

## 2. High-Level System Flow

```text
User
  |
  v
Next.js Frontend (Static Landing + Lazy-Loaded Dashboard)
  |
  +------ Supabase Auth (JWT Authentication)
  |
  v
FastAPI Backend (API v1 + JWT Verification + Validation)
  |
  +------ Supabase PostgreSQL + pgvector (Source of Truth)
  |
  +------ Supabase Private Storage (Resumes & Generated PDFs)
  |
  +------ Redis Queue
             |
             v
         ARQ Worker
             |
             v
     LangGraph Orchestrator
             |
       +-----+-----+
       |           |
       v           v
   AI Agents   Integrations
       |           |
       v           v
  Gemini/Groq   Supported Job Sources / Playwright
       |
       v
  PostgreSQL (Task State, Matches, Logs)
       |
       v
  Frontend Progress Updates (Polling / Status APIs)