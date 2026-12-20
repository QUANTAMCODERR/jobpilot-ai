"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Check, Pause, Play, RefreshCw, TriangleAlert, User } from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { fetchMyProfile, updateMyProfile } from "@/services/profileService";
import type { Profile } from "@/types/profile";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

async function fetchAuthenticatedProfile(): Promise<Profile> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session?.access_token) {
    throw new Error("Session expired. Please sign in again.");
  }

  return fetchMyProfile(session.access_token);
}

export function ProfileCard() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [location, setLocation] = useState("");
  const [yearsOfExperience, setYearsOfExperience] = useState("");
  const [automationEnabled, setAutomationEnabled] = useState(true);

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  function applyProfileData(data: Profile) {
    setProfile(data);
    setFullName(data.full_name ?? "");
    setHeadline(data.headline ?? "");
    setLocation(data.location ?? "");
    setYearsOfExperience(
      data.years_of_experience !== null ? String(data.years_of_experience) : ""
    );
    setAutomationEnabled(data.automation_enabled);
  }

  useEffect(() => {
    let active = true;

    fetchAuthenticatedProfile()
      .then((data) => {
        if (!active) return;
        applyProfileData(data);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Unable to connect to FastAPI backend."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function handleRetry() {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchAuthenticatedProfile();
      applyProfileData(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to FastAPI backend."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaveMessage(null);

    let parsedExperience: number | null = null;
    if (yearsOfExperience.trim() !== "") {
      const numeric = Number(yearsOfExperience);
      if (Number.isNaN(numeric) || numeric < 0 || numeric > 60) {
        setError("Years of experience must be between 0 and 60.");
        return;
      }
      parsedExperience = numeric;
    }

    setIsSaving(true);
    try {
      const supabase = createClient();
      const {
        data: { session },
      } = await supabase.auth.getSession();

      if (!session?.access_token) {
        setError("Session expired. Please sign in again.");
        return;
      }

      const updated = await updateMyProfile(session.access_token, {
        full_name: fullName.trim() || null,
        headline: headline.trim() || null,
        location: location.trim() || null,
        years_of_experience: parsedExperience,
        automation_enabled: automationEnabled,
      });

      applyProfileData(updated);
      setSaveMessage("Profile saved to PostgreSQL!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save profile changes."
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <Card className="border-border">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <User className="h-4 w-4 text-muted-foreground" />
            <CardTitle className="text-lg">
              Career Profile &amp; Automation Control
            </CardTitle>
          </div>
          <CardDescription>
            Synced directly with FastAPI and Supabase PostgreSQL.
          </CardDescription>
        </div>

        {profile && (
          <Badge variant={automationEnabled ? "default" : "secondary"}>
            {automationEnabled ? "Automation Active" : "Automation Paused"}
          </Badge>
        )}
      </CardHeader>

      <CardContent>
        {isLoading ? (
          <div className="space-y-3">
            <div className="h-9 w-full animate-pulse rounded-md bg-muted" />
            <div className="h-9 w-full animate-pulse rounded-md bg-muted" />
            <div className="h-9 w-40 animate-pulse rounded-md bg-muted" />
          </div>
        ) : error && !profile ? (
          <div className="space-y-3 rounded-md border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
            <div className="flex items-start gap-2">
              <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-medium">Could not load profile</p>
                <p className="text-xs opacity-90">{error}</p>
              </div>
            </div>
            <Button variant="outline" size="sm" onClick={() => void handleRetry()}>
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              Retry
            </Button>
          </div>
        ) : (
          <form onSubmit={handleSave} className="space-y-5">
            {error && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive"
              >
                <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {saveMessage && (
              <div
                role="status"
                className="flex items-center gap-2 rounded-md border border-border bg-muted p-3 text-sm text-foreground"
              >
                <Check className="h-4 w-4" />
                <span>{saveMessage}</span>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="profile-full-name">Full Name</Label>
                <Input
                  id="profile-full-name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Tushar Gujjanwar"
                  disabled={isSaving}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="profile-headline">Target Headline</Label>
                <Input
                  id="profile-headline"
                  value={headline}
                  onChange={(e) => setHeadline(e.target.value)}
                  placeholder="Frontend / MERN Stack Developer"
                  disabled={isSaving}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="profile-location">Current Location</Label>
                <Input
                  id="profile-location"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="Pune, India"
                  disabled={isSaving}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="profile-yoe">Years of Experience</Label>
                <Input
                  id="profile-yoe"
                  type="number"
                  min="0"
                  max="60"
                  step="0.5"
                  value={yearsOfExperience}
                  onChange={(e) => setYearsOfExperience(e.target.value)}
                  placeholder="e.g. 0.5"
                  disabled={isSaving}
                />
              </div>
            </div>

            {profile && (
              <div className="space-y-2 rounded-lg border border-border/80 bg-muted/30 p-3 text-xs">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-medium text-muted-foreground">
                    Target Roles:
                  </span>
                  {profile.target_roles.map((role) => (
                    <Badge key={role} variant="outline">
                      {role}
                    </Badge>
                  ))}
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-medium text-muted-foreground">
                    Target Locations:
                  </span>
                  {profile.target_locations.map((loc) => (
                    <Badge key={loc} variant="outline">
                      {loc}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setAutomationEnabled((prev) => !prev)}
                disabled={isSaving}
              >
                {automationEnabled ? (
                  <>
                    <Pause className="mr-1.5 h-3.5 w-3.5" />
                    Pause Daily Search
                  </>
                ) : (
                  <>
                    <Play className="mr-1.5 h-3.5 w-3.5" />
                    Resume Daily Search
                  </>
                )}
              </Button>

              <Button type="submit" disabled={isSaving}>
                {isSaving ? "Saving..." : "Save Profile"}
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}