export type EmploymentType = "full_time" | "internship" | "contract" | "freelance";

export interface SkillItem {
  skill_name: string;
  category: string;
}

export interface ExperienceItem {
  company: string;
  role_title: string;
  employment_type: EmploymentType;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  highlights: string[];
}

export interface ProjectItem {
  title: string;
  description: string | null;
  tech_stack: string[];
  highlights: string[];
  project_url: string | null;
}

export interface EducationItem {
  institution: string;
  degree: string | null;
  field_of_study: string | null;
  start_year: string | null;
  end_year: string | null;
  grade: string | null;
}

export interface CareerProfile {
  id: string;
  user_id: string;
  source_resume_id: string | null;
  full_name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  headline: string | null;
  summary: string | null;
  years_of_experience: number | null;
  technologies: string[];
  certifications: string[];
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  skills: SkillItem[];
  experience: ExperienceItem[];
  projects: ProjectItem[];
  education: EducationItem[];
  is_user_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface CareerProfileUpdatePayload {
  full_name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  headline: string | null;
  summary: string | null;
  years_of_experience: number | null;
  technologies: string[];
  certifications: string[];
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  skills: SkillItem[];
  experience: ExperienceItem[];
  projects: ProjectItem[];
  education: EducationItem[];
}

export interface ResumeItem {
  id: string;
  file_name: string;
  file_type: "pdf" | "docx";
  file_size_bytes: number;
  parse_status: "pending" | "parsed" | "failed";
  parse_error: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ResumeUploadResponse {
  resume: ResumeItem;
  career_profile: CareerProfile;
  extraction_method: string;
}

export interface SignedUrlResponse {
  download_url: string;
  expires_in_seconds: number;
}