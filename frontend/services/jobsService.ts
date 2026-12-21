import type {
  DiscoveryRunResponse,
  EditableMatchStatus,
  JobDetail,
  JobMatchItem,
  ManualJobImportPayload,
} from "@/types/jobs";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function runJobDiscovery(
  accessToken: string
): Promise<DiscoveryRunResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/jobs/discover`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ max_jobs: 20 }),
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to run job discovery.");
  }

  return (await response.json()) as DiscoveryRunResponse;
}

export async function importManualJob(
  accessToken: string,
  payload: ManualJobImportPayload
): Promise<JobMatchItem> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/jobs/manual`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to import job.");
  }

  return (await response.json()) as JobMatchItem;
}

export async function fetchDiscoveredJobs(
  accessToken: string,
  searchQuery?: string
): Promise<JobMatchItem[]> {
  const url = new URL(`${getApiBaseUrl()}/api/v1/jobs`);
  if (searchQuery && searchQuery.trim()) {
    url.searchParams.set("q", searchQuery.trim());
  }

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load discovered jobs.");
  }

  return (await response.json()) as JobMatchItem[];
}

export async function fetchRecommendedMatches(
  accessToken: string
): Promise<JobMatchItem[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/matches`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load recommended matches.");
  }

  return (await response.json()) as JobMatchItem[];
}

export async function fetchJobDetail(
  accessToken: string,
  jobId: string
): Promise<JobDetail> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/jobs/${jobId}`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load job details.");
  }

  return (await response.json()) as JobDetail;
}

export async function updateMatchStatus(
  accessToken: string,
  jobId: string,
  status: EditableMatchStatus
): Promise<JobMatchItem> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/matches/${jobId}/status`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ status }),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to update match status.");
  }

  return (await response.json()) as JobMatchItem;
}