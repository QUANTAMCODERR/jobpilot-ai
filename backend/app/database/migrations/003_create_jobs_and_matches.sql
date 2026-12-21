-- 003_create_jobs_and_matches.sql
-- Creates job_sources, search_runs, jobs, job_skills, and job_matches tables with RLS.

CREATE TABLE IF NOT EXISTS public.job_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('public_api', 'official_api', 'manual')),
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    last_checked_at TIMESTAMPTZ,
    last_status TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.job_sources (name, display_name, source_type, is_enabled)
VALUES
    ('remotive', 'Remotive Public Jobs API', 'public_api', TRUE),
    ('arbeitnow', 'Arbeitnow Public Job Board API', 'public_api', TRUE),
    ('adzuna', 'Adzuna India Jobs API', 'official_api', TRUE),
    ('manual', 'Manual Job Import', 'manual', TRUE)
ON CONFLICT (name) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.search_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    trigger_type TEXT NOT NULL DEFAULT 'manual' CHECK (trigger_type IN ('manual', 'scheduled')),
    status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'partial', 'failed')),
    target_roles TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    target_locations TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    sources_queried TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    source_results JSONB NOT NULL DEFAULT '{}'::JSONB,
    total_fetched INT NOT NULL DEFAULT 0,
    unique_processed INT NOT NULL DEFAULT 0,
    recommended_count INT NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_search_runs_user_started
    ON public.search_runs(user_id, started_at DESC);

CREATE TABLE IF NOT EXISTS public.jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name TEXT NOT NULL REFERENCES public.job_sources(name),
    external_id TEXT,
    dedupe_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    description TEXT NOT NULL,
    required_skills TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    preferred_skills TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    min_experience NUMERIC(4, 1),
    max_experience NUMERIC(4, 1),
    location TEXT,
    is_remote BOOLEAN NOT NULL DEFAULT FALSE,
    salary_text TEXT,
    employment_type TEXT,
    application_url TEXT NOT NULL,
    published_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    is_expired BOOLEAN NOT NULL DEFAULT FALSE,
    is_valid_url BOOLEAN NOT NULL DEFAULT TRUE,
    raw_payload JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_name, external_id)
);

CREATE INDEX IF NOT EXISTS idx_jobs_published_at ON public.jobs(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_source_name ON public.jobs(source_name);

DROP TRIGGER IF EXISTS set_jobs_updated_at ON public.jobs;
CREATE TRIGGER set_jobs_updated_at
    BEFORE UPDATE ON public.jobs
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

CREATE TABLE IF NOT EXISTS public.job_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    skill_name TEXT NOT NULL,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (job_id, skill_name)
);

CREATE INDEX IF NOT EXISTS idx_job_skills_job_id ON public.job_skills(job_id);

CREATE TABLE IF NOT EXISTS public.job_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    search_run_id UUID REFERENCES public.search_runs(id) ON DELETE SET NULL,
    skills_score NUMERIC(5, 2) NOT NULL,
    experience_score NUMERIC(5, 2) NOT NULL,
    role_score NUMERIC(5, 2) NOT NULL,
    education_score NUMERIC(5, 2) NOT NULL,
    location_score NUMERIC(5, 2) NOT NULL,
    total_score NUMERIC(5, 2) NOT NULL,
    weights_used JSONB NOT NULL,
    matched_skills TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    missing_skills TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    unknown_factors TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    match_explanation TEXT,
    is_recommended BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'saved', 'dismissed', 'applied')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, job_id)
);

CREATE INDEX IF NOT EXISTS idx_job_matches_user_score
    ON public.job_matches(user_id, total_score DESC);
CREATE INDEX IF NOT EXISTS idx_job_matches_user_recommended
    ON public.job_matches(user_id, is_recommended, status);

DROP TRIGGER IF EXISTS set_job_matches_updated_at ON public.job_matches;
CREATE TRIGGER set_job_matches_updated_at
    BEFORE UPDATE ON public.job_matches
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

-- Enable RLS
ALTER TABLE public.job_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.search_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.job_matches ENABLE ROW LEVEL SECURITY;

-- Catalog read access for authenticated users
DROP POLICY IF EXISTS "Authenticated users read job_sources" ON public.job_sources;
CREATE POLICY "Authenticated users read job_sources"
    ON public.job_sources FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "Authenticated users read jobs" ON public.jobs;
CREATE POLICY "Authenticated users read jobs"
    ON public.jobs FOR SELECT TO authenticated USING (TRUE);

DROP POLICY IF EXISTS "Authenticated users read job_skills" ON public.job_skills;
CREATE POLICY "Authenticated users read job_skills"
    ON public.job_skills FOR SELECT TO authenticated USING (TRUE);

-- Strict user ownership on search_runs and job_matches
DROP POLICY IF EXISTS "Users manage own search_runs" ON public.search_runs;
CREATE POLICY "Users manage own search_runs"
    ON public.search_runs FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS "Users manage own job_matches" ON public.job_matches;
CREATE POLICY "Users manage own job_matches"
    ON public.job_matches FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);