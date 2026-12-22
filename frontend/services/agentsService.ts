import type {
  AgentExecutionLog,
  AgentTask,
  AgentTaskDetail,
  AutomationStatus,
  DashboardSummary,
  NotificationItem,
} from "@/types/agents";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function triggerAgentPipeline(
  accessToken: string,
  forceWhenPaused = false
): Promise<AgentTask> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/agents/run`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      force_when_paused: forceWhenPaused,
      max_jobs: 20,
      max_prepare_top: 3,
    }),
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to start agent pipeline.");
  }

  return (await response.json()) as AgentTask;
}

export async function fetchAgentTasks(
  accessToken: string
): Promise<AgentTask[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/agents/tasks`, {
    method: "GET",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load agent tasks.");
  }
  return (await response.json()) as AgentTask[];
}

export async function fetchAgentTaskDetail(
  accessToken: string,
  taskId: string
): Promise<AgentTaskDetail> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/agents/tasks/${taskId}`,
    {
      method: "GET",
      headers: { Authorization: `Bearer ${accessToken}` },
    }
  );
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load task details.");
  }
  return (await response.json()) as AgentTaskDetail;
}

export async function fetchRecentAgentLogs(
  accessToken: string
): Promise<AgentExecutionLog[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/agents/logs`, {
    method: "GET",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load agent logs.");
  }
  return (await response.json()) as AgentExecutionLog[];
}

export async function fetchDashboardSummary(
  accessToken: string
): Promise<DashboardSummary> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/dashboard/summary`, {
    method: "GET",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load dashboard summary.");
  }
  return (await response.json()) as DashboardSummary;
}

export async function markNotificationRead(
  accessToken: string,
  notificationId: string
): Promise<NotificationItem> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/dashboard/notifications/${notificationId}/read`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    }
  );
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to mark notification read.");
  }
  return (await response.json()) as NotificationItem;
}

export async function fetchAutomationStatus(
  accessToken: string
): Promise<AutomationStatus> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/automation/status`, {
    method: "GET",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load automation status.");
  }
  return (await response.json()) as AutomationStatus;
}

export async function toggleAutomation(
  accessToken: string,
  enable: boolean
): Promise<AutomationStatus> {
  const endpoint = enable ? "resume" : "pause";
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/automation/${endpoint}`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    }
  );
  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to update automation state.");
  }
  return (await response.json()) as AutomationStatus;
}