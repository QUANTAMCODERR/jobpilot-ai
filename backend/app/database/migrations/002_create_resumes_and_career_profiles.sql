-- 002_create_resumes_and_career_profiles.sql
-- Creates resume metadata and normalized career profile tables with RLS.

CREATE TABLE IF NOT EXISTS public.resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    file_type TEXT NOT NULL CHECK (file_type IN ('pdf', 'docx')),
    mime_type TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 5242880),
    storage_bucket TEXT NOT NULL DEFAULT 'resumes',
    storage_path TEXT NOT NULL UNIQUE,
    raw_text TEXT,
    parse_status TEXT NOT NULL DEFAULT 'pending' CHECK (parse_status IN ('pending', 'parsed', 'failed')),
    parse_error TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resumes_user_created
    ON public.resumes(user_id, created_at DESC);

DROP TRIGGER IF EXISTS set_resumes_updated_at ON public.resumes;
CREATE TRIGGER set_resumes_updated_at
    BEFORE UPDATE ON public.resumes
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

CREATE TABLE IF NOT EXISTS public.career_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES auth.users(id) ON DELETE CASCADE,
    source_resume_id UUID REFERENCES public.resumes(id) ON DELETE SET NULL,
    full_name TEXT,
    email TEXT,
    phone TEXT,
    location TEXT,
    headline TEXT,
    summary TEXT,
    years_of_experience NUMERIC(4, 1),
    technologies TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    certifications TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    linkedin_url TEXT,
    github_url TEXT,
    portfolio_url TEXT,
    is_user_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_career_profiles_user_id
    ON public.career_profiles(user_id);

DROP TRIGGER IF EXISTS set_career_profiles_updated_at ON public.career_profiles;
CREATE TRIGGER set_career_profiles_updated_at
    BEFORE UPDATE ON public.career_profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.update_updated_at_column();

CREATE TABLE IF NOT EXISTS public.resume_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    career_profile_id UUID NOT NULL REFERENCES public.career_profiles(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    skill_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (career_profile_id, skill_name)
);

CREATE INDEX IF NOT EXISTS idx_resume_skills_profile
    ON public.resume_skills(career_profile_id);

CREATE TABLE IF NOT EXISTS public.resume_experience (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    career_profile_id UUID NOT NULL REFERENCES public.career_profiles(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    company TEXT NOT NULL,
    role_title TEXT NOT NULL,
    employment_type TEXT NOT NULL DEFAULT 'full_time'
        CHECK (employment_type IN ('full_time', 'internship', 'contract', 'freelance')),
    location TEXT,
    start_date TEXT,
    end_date TEXT,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    highlights TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resume_experience_profile
    ON public.resume_experience(career_profile_id, sort_order);

CREATE TABLE IF NOT EXISTS public.resume_projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    career_profile_id UUID NOT NULL REFERENCES public.career_profiles(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT,
    tech_stack TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    highlights TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    project_url TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resume_projects_profile
    ON public.resume_projects(career_profile_id, sort_order);

CREATE TABLE IF NOT EXISTS public.resume_education (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    career_profile_id UUID NOT NULL REFERENCES public.career_profiles(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    institution TEXT NOT NULL,
    degree TEXT,
    field_of_study TEXT,
    start_year TEXT,
    end_year TEXT,
    grade TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_resume_education_profile
    ON public.resume_education(career_profile_id, sort_order);

-- Enable Row Level Security (RLS) on all tables
ALTER TABLE public.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.career_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resume_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resume_experience ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resume_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resume_education ENABLE ROW LEVEL SECURITY;

-- Policies for resumes
DROP POLICY IF EXISTS "Users manage own resumes" ON public.resumes;
CREATE POLICY "Users manage own resumes"
    ON public.resumes FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Policies for career_profiles
DROP POLICY IF EXISTS "Users manage own career_profiles" ON public.career_profiles;
CREATE POLICY "Users manage own career_profiles"
    ON public.career_profiles FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Policies for resume_skills
DROP POLICY IF EXISTS "Users manage own resume_skills" ON public.resume_skills;
CREATE POLICY "Users manage own resume_skills"
    ON public.resume_skills FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Policies for resume_experience
DROP POLICY IF EXISTS "Users manage own resume_experience" ON public.resume_experience;
CREATE POLICY "Users manage own resume_experience"
    ON public.resume_experience FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Policies for resume_projects
DROP POLICY IF EXISTS "Users manage own resume_projects" ON public.resume_projects;
CREATE POLICY "Users manage own resume_projects"
    ON public.resume_projects FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);

-- Policies for resume_education
DROP POLICY IF EXISTS "Users manage own resume_education" ON public.resume_education;
CREATE POLICY "Users manage own resume_education"
    ON public.resume_education FOR ALL TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);