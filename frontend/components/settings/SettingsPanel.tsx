"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  Check,
  Clock,
  Pause,
  Play,
  RefreshCw,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import {
  fetchAutomationStatus,
  toggleAutomation,
} from "@/services/agentsService";
import { fetchMyProfile } from "@/services/profileService";
import type { AutomationStatus } from "@/types/agents";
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

async function getAccessToken(): Promise<string> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session?.access_token) {
    throw new Error("Session expired. Please sign in again.");
  }
  return session.access_token;
}

async function fetchInitialSettings(): Promise<AutomationStatus> {
  const token = await getAccessToken();
  return fetchAutomationStatus(token);
}

export function SettingsPanel() {
  const [status, setStatus] = useState<AutomationStatus | null>(null);
  const [rolesText, setRolesText] = useState("");
  const [locationsText, setLocationsText] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isToggling, setIsToggling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    fetchInitialSettings()
      .then((data) => {
        if (!active) return;
        setStatus(data);
        setRolesText(data.target_roles.join(", "));
        setLocationsText(data.target_locations.join(", "));
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load settings."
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

  async function handleRefresh() {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchInitialSettings();
      setStatus(data);
      setRolesText(data.target_roles.join(", "));
      setLocationsText(data.target_locations.join(", "));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings.");
    } finally {
      setIsLoading(false);
    }
  }

  async function handleToggleAutomation() {
    if (!status) return;
    setIsToggling(true);
    setError(null);
    setMessage(null);
    try {
      const token = await getAccessToken();
      const updated = await toggleAutomation(token, !status.automation_enabled);
      setStatus(updated);
      setMessage(
        updated.automation_enabled
          ? "Daily 9:00 AM IST automation resumed."
          : "Daily automation paused."
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to toggle automation."
      );
    } finally {
      setIsToggling(false);
    }
  }

  async function handleSavePreferences(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSaving(true);
    setError(null);
    setMessage(null);

    const targetRoles = rolesText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const targetLocations = locationsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    if (targetRoles.length === 0 || targetLocations.length === 0) {
      setError("Please specify at least one target role and one target location.");
      setIsSaving(false);
      return;
    }

    try {
      const token = await getAccessToken();
      const apiBase =
        process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const response = await fetch(`${apiBase}/api/v1/profile`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          target_roles: targetRoles,
          target_locations: targetLocations,
        }),
      });
      if (!response.ok) {
        const errBody = await response.json().catch(() => null);
        throw new Error(errBody?.detail || "Failed to save preferences.");
      }
      await fetchMyProfile(token);
      setStatus((prev) =>
        prev
          ? { ...prev, target_roles: targetRoles, target_locations: targetLocations }
          : prev
      );
      setMessage("Target roles and locations updated in PostgreSQL!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save preferences."
      );
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <div className="h-64 animate-pulse rounded-xl border border-border bg-muted/40" />
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <div className="flex items-start gap-2">
            <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => void handleRefresh()}>
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
            Retry
          </Button>
        </div>
      )}

      {message && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-border bg-muted p-4 text-sm text-foreground"
        >
          <Check className="h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      {status && (
        <>
          <Card>
            <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <div>
                <CardTitle className="text-lg">
                  Daily Automation Schedule
                </CardTitle>
                <CardDescription>
                  Runs daily at {status.preferred_time_ist} AM ({status.timezone})
                  with strict user approval enforcement.
                </CardDescription>
              </div>
              <Badge variant={status.automation_enabled ? "default" : "secondary"}>
                {status.automation_enabled ? "Active" : "Paused"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 text-xs sm:grid-cols-3">
                <div className="rounded-lg border border-border p-3">
                  <p className="text-muted-foreground">Daily Job Cap</p>
                  <p className="mt-1 text-base font-semibold">
                    Max {status.daily_max_jobs} unique jobs
                  </p>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <p className="text-muted-foreground">Minimum Match Score</p>
                  <p className="mt-1 text-base font-semibold">
                    {status.min_match_score}%+
                  </p>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <p className="text-muted-foreground">Application Mode</p>
                  <p className="mt-1 inline-flex items-center gap-1 text-base font-semibold">
                    <ShieldCheck className="h-4 w-4" />
                    Approval Required
                  </p>
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-border pt-4">
                <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Clock className="h-3.5 w-3.5" />
                  Scheduled workflows can be paused or resumed anytime.
                </span>
                <Button
                  variant={status.automation_enabled ? "outline" : "default"}
                  size="sm"
                  disabled={isToggling}
                  onClick={() => void handleToggleAutomation()}
                >
                  {status.automation_enabled ? (
                    <>
                      <Pause className="mr-1.5 h-3.5 w-3.5" />
                      Pause Automation
                    </>
                  ) : (
                    <>
                      <Play className="mr-1.5 h-3.5 w-3.5" />
                      Resume Automation
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                Target Roles &amp; Locations
              </CardTitle>
              <CardDescription>
                Used by Job Search Agent and Matching Agent during discovery and
                daily runs.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSavePreferences} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="pref-roles">
                    Target Roles (comma-separated)
                  </Label>
                  <Input
                    id="pref-roles"
                    value={rolesText}
                    onChange={(e) => setRolesText(e.target.value)}
                    placeholder="Frontend Developer, MERN Stack Developer, React Developer"
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="pref-locs">
                    Target Locations (comma-separated)
                  </Label>
                  <Input
                    id="pref-locs"
                    value={locationsText}
                    onChange={(e) => setLocationsText(e.target.value)}
                    placeholder="India, Remote"
                  />
                </div>
                <div className="flex justify-end">
                  <Button type="submit" size="sm" disabled={isSaving}>
                    {isSaving ? "Saving..." : "Save Search Preferences"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}