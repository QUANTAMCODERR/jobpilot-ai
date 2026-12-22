"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  Clock,
  ExternalLink,
  RefreshCw,
  Send,
  ShieldCheck,
  TriangleAlert,
  X,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import {
  decideApproval,
  fetchPendingApprovals,
  submitApprovedApplication,
} from "@/services/applicationsService";
import type { ApplicationItem } from "@/types/applications";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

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

async function loadApprovals(): Promise<ApplicationItem[]> {
  const token = await getAccessToken();
  return fetchPendingApprovals(token);
}

export function ApprovalsQueue() {
  const [items, setItems] = useState<ApplicationItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    loadApprovals()
      .then((data) => {
        if (!active) return;
        setItems(data);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load pending approvals."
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
      const data = await loadApprovals();
      setItems(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load pending approvals."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleDecision(
    applicationId: string,
    decision: "approved" | "rejected"
  ) {
    setBusyId(applicationId);
    setError(null);
    setStatusMessage(null);
    try {
      const token = await getAccessToken();
      const updated = await decideApproval(token, applicationId, decision);
      if (decision === "rejected") {
        setItems((prev) => prev.filter((item) => item.id !== applicationId));
        setStatusMessage("Application rejected and moved out of queue.");
      } else {
        setItems((prev) =>
          prev.map((item) => (item.id === applicationId ? updated : item))
        );
        setStatusMessage(
          "Application explicitly approved! You can now open the apply page and confirm submission."
        );
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to record decision."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleSubmit(
    applicationId: string,
    outcome: "submitted" | "uncertain"
  ) {
    setBusyId(applicationId);
    setError(null);
    setStatusMessage(null);
    try {
      const token = await getAccessToken();
      await submitApprovedApplication(token, applicationId, outcome);
      setItems((prev) => prev.filter((item) => item.id !== applicationId));
      setStatusMessage(
        outcome === "submitted"
          ? "Application recorded as Submitted in Application Tracker!"
          : "Submission outcome was uncertain — marked as Unverified (no blind retry)."
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to submit application."
      );
    } finally {
      setBusyId(null);
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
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

      {statusMessage && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-border bg-muted p-4 text-sm text-foreground"
        >
          <Check className="h-4 w-4 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {items.length === 0 ? (
        <Card>
          <CardContent className="space-y-3 py-12 text-center">
            <Clock className="mx-auto h-7 w-7 text-muted-foreground" />
            <p className="text-sm font-medium">
              No pending application approvals right now.
            </p>
            <p className="text-xs text-muted-foreground">
              Prepare an application from any job detail page or Resume Studio to
              review and approve it here.
            </p>
            <Link href="/jobs" className={buttonVariants({ size: "sm" })}>
              Browse Jobs
            </Link>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-5">
          {items.map((item) => {
            const candidate = item.prepared_payload.candidate;
            const materials = item.prepared_payload.materials;
            const fields = item.prepared_payload.detected_form_fields || [];
            const blocker = item.prepared_payload.blocker_reason;
            const isApproved =
              item.approval_status === "approved" && item.status === "approved";

            return (
              <Card key={item.id} className="border-border">
                <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={isApproved ? "default" : "secondary"}>
                        {isApproved ? "Approved — Ready to Submit" : "Pending Your Approval"}
                      </Badge>
                      <Badge variant="outline" className="gap-1">
                        <ShieldCheck className="h-3 w-3" />
                        Backend Guardrail Active
                      </Badge>
                    </div>
                    <CardTitle className="text-xl">{item.job_title}</CardTitle>
                    <CardDescription>
                      {item.company} • {item.location || "Remote / India"}
                    </CardDescription>
                  </div>

                  <a
                    href={item.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonVariants({ variant: "outline", size: "sm" })}
                  >
                    Open Application Page
                    <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
                  </a>
                </CardHeader>

                <CardContent className="space-y-4">
                  <div className="grid gap-4 rounded-lg border border-border bg-muted/30 p-4 text-xs sm:grid-cols-2">
                    <div className="space-y-1">
                      <p className="font-semibold uppercase text-muted-foreground">
                        Prepared Candidate Details
                      </p>
                      <p>Name: {candidate?.full_name || "Not set"}</p>
                      <p>Email: {candidate?.email || "Not set"}</p>
                      <p>Phone: {candidate?.phone || "Not set"}</p>
                      <p>Location: {candidate?.location || "Not set"}</p>
                    </div>
                    <div className="space-y-1">
                      <p className="font-semibold uppercase text-muted-foreground">
                        Application Materials
                      </p>
                      <p>
                        Tailored Resume:{" "}
                        <strong>
                          {materials?.has_tailored_resume
                            ? materials.tailored_resume_approved
                              ? "Ready & Approved"
                              : "Ready (Review in Studio)"
                            : "Not tailored yet"}
                        </strong>
                      </p>
                      <p>
                        Cover Letter:{" "}
                        <strong>
                          {materials?.has_cover_letter
                            ? materials.cover_letter_approved
                              ? "Ready & Approved"
                              : "Ready (Review in Studio)"
                            : "Not generated yet"}
                        </strong>
                      </p>
                      <Link
                        href={`/resume-studio?jobId=${item.job_id}`}
                        className="inline-block pt-1 font-medium underline underline-offset-4"
                      >
                        Edit Materials in Resume Studio
                      </Link>
                    </div>
                  </div>

                  {materials?.cover_letter_excerpt && (
                    <div className="rounded-lg border border-border p-3 text-xs text-muted-foreground">
                      <span className="font-semibold text-foreground">
                        Cover Letter Preview:
                      </span>{" "}
                      {materials.cover_letter_excerpt}...
                    </div>
                  )}

                  {fields.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      <span className="font-medium text-muted-foreground">
                        Detected Form Fields:
                      </span>
                      {fields.map((f) => (
                        <Badge key={f} variant="outline">
                          {f}
                        </Badge>
                      ))}
                    </div>
                  )}

                  {blocker && (
                    <div className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                      <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>{blocker}</span>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
                    {!isApproved ? (
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleDecision(item.id, "rejected")}
                        >
                          <X className="mr-1.5 h-4 w-4" />
                          Reject
                        </Button>
                        <Button
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleDecision(item.id, "approved")}
                        >
                          <Check className="mr-1.5 h-4 w-4" />
                          Approve Application
                        </Button>
                      </div>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleSubmit(item.id, "uncertain")}
                        >
                          <TriangleAlert className="mr-1.5 h-4 w-4" />
                          Outcome Uncertain (Mark Unverified)
                        </Button>
                        <Button
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleSubmit(item.id, "submitted")}
                        >
                          <Send className="mr-1.5 h-4 w-4" />
                          Confirm &amp; Mark Submitted
                        </Button>
                      </div>
                    )}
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