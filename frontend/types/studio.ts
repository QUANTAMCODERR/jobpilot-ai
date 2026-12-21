export interface TailoredExperienceItem {
  company: string;
  role_title: string;
  start_date: string | null;
  end_date: string | null;
  highlights: string[];
}

export interface TailoredProjectItem {
  title: string;
  description: string | null;
  tech_stack: string[];
  highlights: string[];
}

export interface TailoredResume {
  id: string;
  user_id: string;
  job_id: string;
  career_profile_id: string | null;
  headline: string | null;
  tailored_summary: string | null;
  highlighted_skills: string[];
  tailored_experience: TailoredExperienceItem[];
  tailored_projects: TailoredProjectItem[];
  ats_keywords_matched: string[];
  generation_method: string;
  is_user_approved: boolean;
  created_at: string;
  updated_at: string;
}

export interface CoverLetter {
  id: string;
  user_id: string;
  job_id: string;
  tailored_resume_id: string | null;
  subject_line: string | null;
  content: string;
  generation_method: string;
  is_user_approved: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudioBundle {
  job_id: string;
  job_title: string;
  company: string;
  tailored_resume: TailoredResume | null;
  cover_letter: CoverLetter | null;
}

export interface TailoredResumeUpdatePayload {
  headline: string | null;
  tailored_summary: string | null;
  highlighted_skills: string[];
  tailored_experience: TailoredExperienceItem[];
  tailored_projects: TailoredProjectItem[];
  is_user_approved: boolean;
}

export interface CoverLetterUpdatePayload {
  subject_line: string | null;
  content: string;
  is_user_approved: boolean;
}