import type {
  ApplicationItem,
  BatchPrepareResponse,
  TrackerDashboardResponse,
  TrackerEditableStatus,
} from "@/types/applications";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function prepareApplication(
  accessToken: string,
  jobId: string,
  submissionNotes?: string
): Promise<ApplicationItem> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/applications/prepare`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      job_id: jobId,
      submission_notes: submissionNotes || null,
    }),
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to prepare application.");
  }

  return (await response.json()) as ApplicationItem;
}

export async function prepareBatchApplications(
  accessToken: string,
  maxPrepare = 10
): Promise<BatchPrepareResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/applications/prepare-batch`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ max_prepare: maxPrepare }),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(
      errorBody?.detail || "Failed to batch prepare applications."
    );
  }

  return (await response.json()) as BatchPrepareResponse;
}

export async function fetchPendingApprovals(
  accessToken: string
): Promise<ApplicationItem[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/approvals`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load pending approvals.");
  }

  return (await response.json()) as ApplicationItem[];
}

export async function decideApproval(
  accessToken: string,
  applicationId: string,
  decision: "approved" | "rejected",
  note?: string
): Promise<ApplicationItem> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/approvals/${applicationId}/decide`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ decision, note: note || null }),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to record approval decision.");
  }

  return (await response.json()) as ApplicationItem;
}

export async function submitApprovedApplication(
  accessToken: string,
  applicationId: string,
  submissionOutcome: "submitted" | "uncertain",
  notes?: string
): Promise<ApplicationItem> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/applications/${applicationId}/submit`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        submission_outcome: submissionOutcome,
        notes: notes || null,
      }),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to submit application.");
  }

  return (await response.json()) as ApplicationItem;
}

export async function fetchTrackerDashboard(
  accessToken: string,
  statusFilter?: string
): Promise<TrackerDashboardResponse> {
  const url = new URL(`${getApiBaseUrl()}/api/v1/applications`);
  if (statusFilter) {
    url.searchParams.set("status", statusFilter);
  }

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load application tracker.");
  }

  return (await response.json()) as TrackerDashboardResponse;
}

export async function updateTrackerApplication(
  accessToken: string,
  applicationId: string,
  payload: {
    status: TrackerEditableStatus;
    follow_up_date?: string | null;
    submission_notes?: string | null;
  }
): Promise<ApplicationItem> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/applications/${applicationId}`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to update application.");
  }

  return (await response.json()) as ApplicationItem;
}