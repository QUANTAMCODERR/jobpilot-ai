import type { Profile, ProfileUpdatePayload } from "@/types/profile";

function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function fetchMyProfile(accessToken: string): Promise<Profile> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/profile`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to load profile from API.");
  }

  return (await response.json()) as Profile;
}

export async function updateMyProfile(
  accessToken: string,
  payload: ProfileUpdatePayload
): Promise<Profile> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/profile`, {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new Error(errorBody?.detail || "Failed to update profile.");
  }

  return (await response.json()) as Profile;
}