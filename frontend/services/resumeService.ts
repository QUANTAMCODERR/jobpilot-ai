import type {
  CareerProfile,
  CareerProfileUpdatePayload,
  ResumeItem,
  ResumeUploadResponse,
  SignedUrlResponse,
} from "@/types/resume";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function uploadResumeFile(
  accessToken: string,
  file: File
): Promise<ResumeUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${getApiBaseUrl()}/api/v1/resumes/upload`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
    body: formData,
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to upload and parse resume.");
  }

  return (await response.json()) as ResumeUploadResponse;
}

export async function fetchResumes(accessToken: string): Promise<ResumeItem[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/resumes`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load resumes.");
  }

  return (await response.json()) as ResumeItem[];
}

export async function fetchCareerProfile(
  accessToken: string
): Promise<CareerProfile | null> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/resumes/career-profile`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load career profile.");
  }

  return (await response.json()) as CareerProfile;
}

export async function updateCareerProfile(
  accessToken: string,
  payload: CareerProfileUpdatePayload
): Promise<CareerProfile> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/resumes/career-profile`,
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
    throw new Error(errorBody?.detail || "Failed to save career profile.");
  }

  return (await response.json()) as CareerProfile;
}

export async function fetchSignedDownloadUrl(
  accessToken: string,
  resumeId: string
): Promise<SignedUrlResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/resumes/${resumeId}/download-url`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to generate download link.");
  }

  return (await response.json()) as SignedUrlResponse;
}

export async function deleteResumeById(
  accessToken: string,
  resumeId: string
): Promise<void> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/resumes/${resumeId}`,
    {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${accessToken}`,
      },
    }
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to delete resume.");
  }
}