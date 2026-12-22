export type TaskStatus = "queued" | "running" | "completed" | "failed" | "paused";
export type StepStatus = "started" | "completed" | "skipped" | "failed";

export interface AgentTask {
  id: string;
  user_id: string;
  task_type: string;
  status: TaskStatus;
  current_agent: string | null;
  input_payload: Record<string, unknown>;
  result_summary: Record<string, unknown>;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentExecutionLog {
  id: string;
  task_id: string;
  agent_name: string;
  step_status: StepStatus;
  message: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AgentTaskDetail {
  task: AgentTask;
  logs: AgentExecutionLog[];
}

export interface NotificationItem {
  id: string;
  task_id: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface DashboardSummary {
  automation_enabled: boolean;
  timezone: string;
  daily_max_jobs: number;
  min_match_score: number;
  has_career_profile: boolean;
  discovered_jobs_count: number;
  recommended_jobs_count: number;
  pending_approvals_count: number;
  submitted_count: number;
  unverified_count: number;
  unread_notifications_count: number;
  latest_task: AgentTask | null;
  notifications: NotificationItem[];
}

export interface AutomationStatus {
  automation_enabled: boolean;
  timezone: string;
  preferred_time_ist: string;
  daily_max_jobs: number;
  min_match_score: number;
  target_roles: string[];
  target_locations: string[];
}