export type ApplicationStatus =
  | "prepared"
  | "pending_approval"
  | "approved"
  | "submitted"
  | "unverified"
  | "interview"
  | "rejected"
  | "withdrawn";

export type ApprovalStatus = "pending" | "approved" | "rejected";
export type TrackerEditableStatus =
  | "submitted"
  | "unverified"
  | "interview"
  | "rejected"
  | "withdrawn";

export interface PreparedPayload {
  candidate?: {
    full_name?: string | null;
    email?: string | null;
    phone?: string | null;
    location?: string | null;
    linkedin_url?: string | null;
    github_url?: string | null;
    portfolio_url?: string | null;
  };
  materials?: {
    has_tailored_resume?: boolean;
    tailored_resume_approved?: boolean;
    has_cover_letter?: boolean;
    cover_letter_approved?: boolean;
    cover_letter_excerpt?: string | null;
    cover_letter_text?: string | null;
  };
  prep_mode?: string;
  page_title?: string | null;
  detected_form_fields?: string[];
  blocker_reason?: string | null;
}

export interface ApplicationItem {
  id: string;
  user_id: string;
  job_id: string;
  job_title: string;
  company: string;
  location: string | null;
  application_url: string;
  tailored_resume_id: string | null;
  cover_letter_id: string | null;
  status: ApplicationStatus;
  approval_status: ApprovalStatus;
  approved_at: string | null;
  decision_note: string | null;
  prepared_payload: PreparedPayload;
  submission_notes: string | null;
  applied_at: string | null;
  follow_up_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface BatchPrepareResponse {
  prepared_count: number;
  skipped_duplicates: number;
  failed_count: number;
  applications: ApplicationItem[];
}

export interface ApplicationStats {
  total: number;
  pending_approval: number;
  approved: number;
  submitted: number;
  unverified: number;
  interview: number;
  rejected: number;
}

export interface TrackerDashboardResponse {
  stats: ApplicationStats;
  applications: ApplicationItem[];
}