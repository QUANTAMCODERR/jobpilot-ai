# JobPilot AI — Database Design (PostgreSQL + RLS)

Managed via incremental SQL migrations under `backend/app/database/migrations/` and accessed directly via `asyncpg` connection pooling (`ssl="require"`, `statement_cache_size=0` for Supabase Session Pooler compatibility).

## Schema Modules

1. **`001_create_profiles.sql`:** `profiles` (linked 1:1 to `auth.users`, target roles/locations, `automation_enabled` flag).
2. **`002_create_resumes_and_career_profiles.sql`:** `resumes`, `career_profiles`, `resume_skills`, `resume_experience`, `resume_projects`, `resume_education`.
3. **`003_create_jobs_and_matches.sql`:** `job_sources`, `search_runs`, `jobs` (unique `dedupe_key`), `job_skills`, `job_matches` (unique `(user_id, job_id)`).
4. **`004_create_tailored_materials.sql`:** `tailored_resumes`, `cover_letters` (unique `(user_id, job_id)`).
5. **`005_create_applications_and_approvals.sql`:** `applications` (unique `(user_id, job_id)`), `application_approvals`, `application_events`.
6. **`006_create_agent_tables.sql`:** `agent_tasks`, `agent_execution_logs`, `agent_checkpoints`, `notifications`.

## Security Controls
- Row Level Security (RLS) is enabled on every table.
- All user-owned tables enforce `(SELECT auth.uid()) = user_id` (or `id` on `profiles`).
- Backend `asyncpg` repositories additionally scope every query/mutation by verified JWT `current_user.id`.