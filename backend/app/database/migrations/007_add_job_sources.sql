-- 007_add_job_sources.sql
-- Registers additional permitted public APIs and Google Search integration.

INSERT INTO public.job_sources (name, display_name, source_type, is_enabled)
VALUES
    ('jobicy', 'Jobicy Public Remote Jobs API', 'public_api', TRUE),
    ('remoteok', 'RemoteOK Public JSON Feed', 'public_api', TRUE),
    ('google_search', 'Google Search (LinkedIn / Naukri / Indeed)', 'official_api', TRUE)
ON CONFLICT (name) DO NOTHING;