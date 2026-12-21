export type MatchStatus = "new" | "saved" | "dismissed" | "applied";
export type EditableMatchStatus = "new" | "saved" | "dismissed";

export interface JobMatchItem {
  match_id: string;
  job_id: string;
  source_name: string;
  title: string;
  company: string;
  location: string | null;
  is_remote: boolean;
  salary_text: string | null;
  employment_type: string | null;
  application_url: string;
  published_at: string | null;
  required_skills: string[];
  min_experience: number | null;
  max_experience: number | null;
  skills_score: number;
  experience_score: number;
  role_score: number;
  education_score: number;
  location_score: number;
  total_score: number;
  weights_used: Record<string, number>;
  matched_skills: string[];
  missing_skills: string[];
  unknown_factors: string[];
  match_explanation: string | null;
  is_recommended: boolean;
  status: MatchStatus;
  created_at: string;
}

export interface JobDetail extends JobMatchItem {
  description: string;
}

export interface SearchRun {
  id: string;
  trigger_type: string;
  status: string;
  target_roles: string[];
  target_locations: string[];
  sources_queried: string[];
  source_results: Record<
    string,
    {
      status: string;
      fetched_count: number;
      eligible_count: number;
      error?: string | null;
    }
  >;
  total_fetched: number;
  unique_processed: number;
  recommended_count: number;
  started_at: string;
  completed_at: string | null;
}

export interface DiscoveryRunResponse {
  search_run: SearchRun;
  matches: JobMatchItem[];
}

export interface ManualJobImportPayload {
  title: string;
  company: string;
  description: string;
  application_url: string;
  location: string;
  is_remote: boolean;
}