export interface Profile {
  id: string;
  email: string;
  full_name: string | null;
  headline: string | null;
  target_roles: string[];
  target_locations: string[];
  years_of_experience: number | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  automation_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProfileUpdatePayload {
  full_name?: string | null;
  headline?: string | null;
  years_of_experience?: number | null;
  location?: string | null;
  automation_enabled?: boolean;
}