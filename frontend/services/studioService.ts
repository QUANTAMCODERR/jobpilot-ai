import type {
  CoverLetter,
  CoverLetterUpdatePayload,
  StudioBundle,
  TailoredResume,
  TailoredResumeUpdatePayload,
} from "@/types/studio";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function generateStudioBundle(
  accessToken: string,
  jobId: string
): Promise<StudioBundle> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/studio/jobs/${jobId}/generate`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(
      errorBody?.detail || "Failed to generate tailored materials."
    );
  }

  return (await response.json()) as StudioBundle;
}

export async function fetchStudioBundle(
  accessToken: string,
  jobId: string
): Promise<StudioBundle> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/studio/jobs/${jobId}`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load studio materials.");
  }

  return (await response.json()) as StudioBundle;
}

export async function saveTailoredResume(
  accessToken: string,
  jobId: string,
  payload: TailoredResumeUpdatePayload
): Promise<TailoredResume> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/studio/jobs/${jobId}/resume`,
    {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to save tailored resume.");
  }

  return (await response.json()) as TailoredResume;
}

export async function saveCoverLetter(
  accessToken: string,
  jobId: string,
  payload: CoverLetterUpdatePayload
): Promise<CoverLetter> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/studio/jobs/${jobId}/cover-letter`,
    {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to save cover letter.");
  }

  return (await response.json()) as CoverLetter;
}

export async function downloadAtsPdf(
  accessToken: string,
  jobId: string
): Promise<Blob> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/studio/jobs/${jobId}/resume/pdf`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to download ATS PDF.");
  }

  return await response.blob();
}