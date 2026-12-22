"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  ExternalLink,
  FileText,
  RefreshCw,
  TriangleAlert,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import {
  fetchTrackerDashboard,
  updateTrackerApplication,
} from "@/services/applicationsService";
import type {
  ApplicationItem,
  ApplicationStats,
  TrackerEditableStatus,
} from "@/types/applications";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";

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

async function loadTrackerData(statusFilter?: string) {
  const token = await getAccessToken();
  return fetchTrackerDashboard(token, statusFilter);
}

export function ApplicationTracker() {
  const [stats, setStats] = useState<ApplicationStats | null>(null);
  const [applications, setApplications] = useState<ApplicationItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [followUpEdits, setFollowUpEdits] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    loadTrackerData()
      .then((data) => {
        if (!active) return;
        setStats(data.stats);
        setApplications(data.applications);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load tracker."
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

  async function handleFilterChange(nextFilter: string) {
    setStatusFilter(nextFilter);
    setIsLoading(true);
    setError(null);
    try {
      const data = await loadTrackerData(nextFilter || undefined);
      setStats(data.stats);
      setApplications(data.applications);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tracker.");
    } finally {
      setIsLoading(false);
    }
  }

  async function handleUpdateItem(
    appId: string,
    nextStatus: TrackerEditableStatus,
    followUpDate: string | null
  ) {
    setBusyId(appId);
    setError(null);
    setMessage(null);
    try {
      const token = await getAccessToken();
      await updateTrackerApplication(token, appId, {
        status: nextStatus,
        follow_up_date: followUpDate || null,
      });
      const refreshed = await loadTrackerData(statusFilter || undefined);
      setStats(refreshed.stats);
      setApplications(refreshed.applications);
      setMessage("Application tracker updated.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update application."
      );
    } finally {
      setBusyId(null);
    }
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
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleFilterChange(statusFilter)}
          >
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

      {/* Stats Grid */}
      {stats && (
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: "Total", value: stats.total },
            { label: "Pending Approval", value: stats.pending_approval },
            { label: "Submitted", value: stats.submitted },
            { label: "Unverified", value: stats.unverified },
            { label: "Interviews", value: stats.interview },
            { label: "Rejected", value: stats.rejected },
          ].map((stat) => (
            <Card key={stat.label}>
              <CardContent className="pt-4">
                <p className="text-xs text-muted-foreground">{stat.label}</p>
                <p className="mt-1 text-2xl font-bold">{stat.value}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: "", label: "All" },
          { key: "pending_approval", label: "Pending Approval" },
          { key: "approved", label: "Approved" },
          { key: "submitted", label: "Submitted" },
          { key: "unverified", label: "Unverified" },
          { key: "interview", label: "Interview" },
          { key: "rejected", label: "Rejected" },
        ].map((tab) => (
          <Button
            key={tab.key || "all"}
            variant={statusFilter === tab.key ? "default" : "outline"}
            size="sm"
            onClick={() => void handleFilterChange(tab.key)}
          >
            {tab.label}
          </Button>
        ))}
      </div>

      {/* Applications List */}
      {isLoading ? (
        <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
      ) : applications.length === 0 ? (
        <Card>
          <CardContent className="space-y-3 py-12 text-center">
            <FileText className="mx-auto h-7 w-7 text-muted-foreground" />
            <p className="text-sm font-medium">
              No applications recorded in this view yet.
            </p>
            <Link href="/jobs" className={buttonVariants({ size: "sm" })}>
              Explore Jobs &amp; Prepare
            </Link>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {applications.map((app) => {
            const currentFollowUp =
              followUpEdits[app.id] ?? app.follow_up_date ?? "";
            return (
              <Card key={app.id}>
                <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div>
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      <Badge className="capitalize">
                        {app.status.replace("_", " ")}
                      </Badge>
                      <Badge variant="outline" className="capitalize">
                        Approval: {app.approval_status}
                      </Badge>
                    </div>
                    <CardTitle className="text-lg">{app.job_title}</CardTitle>
                    <CardDescription>
                      {app.company} • {app.location || "Remote / India"}
                      {app.applied_at &&
                        ` • Applied: ${new Date(app.applied_at).toLocaleDateString()}`}
                    </CardDescription>
                  </div>

                  <a
                    href={app.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonVariants({ variant: "outline", size: "sm" })}
                  >
                    Listing
                    <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
                  </a>
                </CardHeader>

                <CardContent className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <label
                      htmlFor={`followup-${app.id}`}
                      className="text-xs text-muted-foreground"
                    >
                      Follow-up Date:
                    </label>
                    <Input
                      id={`followup-${app.id}`}
                      type="date"
                      value={currentFollowUp}
                      onChange={(e) =>
                        setFollowUpEdits((prev) => ({
                          ...prev,
                          [app.id]: e.target.value,
                        }))
                      }
                      className="h-8 w-40"
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {app.approval_status === "approved" ? (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={busyId === app.id}
                          onClick={() =>
                            void handleUpdateItem(
                              app.id,
                              "interview",
                              currentFollowUp
                            )
                          }
                        >
                          Mark Interview
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={busyId === app.id}
                          onClick={() =>
                            void handleUpdateItem(
                              app.id,
                              "rejected",
                              currentFollowUp
                            )
                          }
                        >
                          Mark Rejected
                        </Button>
                      </>
                    ) : (
                      <Link
                        href="/approvals"
                        className={buttonVariants({ variant: "outline", size: "sm" })}
                      >
                        Review in Approvals
                      </Link>
                    )}
                    <Button
                      size="sm"
                      disabled={busyId === app.id}
                      onClick={() =>
                        void handleUpdateItem(
                          app.id,
                          (app.status === "pending_approval" ||
                          app.status === "approved" ||
                          app.status === "prepared"
                            ? "unverified"
                            : app.status) as TrackerEditableStatus,
                          currentFollowUp
                        )
                      }
                    >
                      Save Follow-up
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}