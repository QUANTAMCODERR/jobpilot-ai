-- 004_create_tailored_materials.sql
-- Creates tailored_resumes and cover_letters tables with strict user RLS.

CREATE TABLE IF NOT EXISTS public.tailored_resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    career_profile_id UUID REFERENCES public.career_profiles(id) ON DELETE SET NULL,
    headline TEXT,
    tailored_summary TEXT,
    highlighted_skills TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    tailored_experience JSONB NOT NULL DEFAULT '[]'::JSONB,
    tailored_projects JSONB NOT NULL DEFAULT '[]'::JSONB,
    ats_keywords_matched TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    generation_method TEXT NOT NULL DEFAULT 'deterministic',
    is_user_approved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, job_id)
);

CREATE INDEX IF NOT EXISTS idx_tailored_resumes_user_job
    ON public.tailored_resumes(user_id, job_id);

DROP TRIGGER IF EXISTS set_tailored_resumes_updated_at ON public.tailored_resumes;
CREATE TRIGGER set_tailored_resumes_updated_at
    BEFORE UPDATE ON public.tailored_resumes
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

CREATE TABLE IF NOT EXISTS public.cover_letters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
    tailored_resume_id UUID REFERENCES public.tailored_resumes(id) ON DELETE SET NULL,
    subject_line TEXT,
    content TEXT NOT NULL,
    generation_method TEXT NOT NULL DEFAULT 'deterministic',
    is_user_approved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, job_id)
);

CREATE INDEX IF NOT EXISTS idx_cover_letters_user_job
    ON public.cover_letters(user_id, job_id);

DROP TRIGGER IF EXISTS set_cover_letters_updated_at ON public.cover_letters;
CREATE TRIGGER set_cover_letters_updated_at
    BEFORE UPDATE ON public.cover_letters
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

ALTER TABLE public.tailored_resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cover_letters ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users manage own tailored_resumes" ON public.tailored_resumes;
CREATE POLICY "Users manage own tailored_resumes"
    ON public.tailored_resumes FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS "Users manage own cover_letters" ON public.cover_letters;
CREATE POLICY "Users manage own cover_letters"
    ON public.cover_letters FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);