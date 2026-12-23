"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Clock,
  Copy,
  Download,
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
import { downloadAtsPdf } from "@/services/studioService";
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
  const [viewMode, setViewMode] = useState<"guided" | "list">("guided");
  const [activeIndex, setActiveIndex] = useState(0);
  const [copiedId, setCopiedId] = useState<string | null>(null);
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
    decision: "approved" | "rejected",
    openUrlAfterApprove?: string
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
        if (openUrlAfterApprove) {
          window.open(openUrlAfterApprove, "_blank", "noopener,noreferrer");
          setStatusMessage(
            "Explicitly approved & opened apply page! Once submitted, click 'Mark Submitted & Next'."
          );
        } else {
          setStatusMessage(
            "Application explicitly approved! You can now open the apply page and confirm submission."
          );
        }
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

  async function handleCopyCoverLetter(item: ApplicationItem) {
    const text =
      item.prepared_payload.materials?.cover_letter_text ||
      item.prepared_payload.materials?.cover_letter_excerpt;
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(item.id);
      setTimeout(() => setCopiedId((curr) => (curr === item.id ? null : curr)), 2000);
    } catch {
      setError("Could not copy cover letter to clipboard.");
    }
  }

  async function handleDownloadPdf(item: ApplicationItem) {
    setBusyId(item.id);
    setError(null);
    try {
      const token = await getAccessToken();
      const blob = await downloadAtsPdf(token, item.job_id);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `JobPilot_ATS_${item.company.replaceAll(" ", "_")}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to download tailored ATS PDF."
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

  const safeIndex = Math.min(activeIndex, Math.max(0, items.length - 1));
  const displayedItems =
    viewMode === "guided" && items.length > 0 ? [items[safeIndex]] : items;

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

      {items.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-background p-3">
          <div className="flex items-center gap-2">
            <Button
              variant={viewMode === "guided" ? "default" : "outline"}
              size="sm"
              onClick={() => setViewMode("guided")}
            >
              Guided 1-by-1 Queue ({items.length})
            </Button>
            <Button
              variant={viewMode === "list" ? "default" : "outline"}
              size="sm"
              onClick={() => setViewMode("list")}
            >
              All Cards View
            </Button>
          </div>

          {viewMode === "guided" && (
            <div className="flex items-center gap-2 text-xs">
              <span className="font-medium text-muted-foreground">
                Application {safeIndex + 1} of {items.length}
              </span>
              <Button
                variant="outline"
                size="xs"
                disabled={safeIndex === 0}
                onClick={() => setActiveIndex((i) => Math.max(0, i - 1))}
              >
                <ArrowLeft className="mr-1 h-3 w-3" />
                Prev
              </Button>
              <Button
                variant="outline"
                size="xs"
                disabled={safeIndex >= items.length - 1}
                onClick={() =>
                  setActiveIndex((i) => Math.min(items.length - 1, i + 1))
                }
              >
                Next
                <ArrowRight className="ml-1 h-3 w-3" />
              </Button>
            </div>
          )}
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
              Use &ldquo;Prepare All Recommended&rdquo; on Recommended Jobs or
              prepare an application from any job detail page.
            </p>
            <Link href="/recommended" className={buttonVariants({ size: "sm" })}>
              Go to Recommended Jobs
            </Link>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-5">
          {displayedItems.map((item) => {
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
                        {isApproved
                          ? "Approved — Ready to Submit"
                          : "Pending Your Approval"}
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

                  <div className="flex flex-wrap items-center gap-2">
                    {materials?.has_tailored_resume && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busyId === item.id}
                        onClick={() => void handleDownloadPdf(item)}
                      >
                        <Download className="mr-1.5 h-3.5 w-3.5" />
                        ATS PDF
                      </Button>
                    )}
                    {(materials?.cover_letter_text ||
                      materials?.cover_letter_excerpt) && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => void handleCopyCoverLetter(item)}
                      >
                        <Copy className="mr-1.5 h-3.5 w-3.5" />
                        {copiedId === item.id ? "Copied!" : "Copy Cover Letter"}
                      </Button>
                    )}
                    <a
                      href={item.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({
                        variant: "outline",
                        size: "sm",
                      })}
                    >
                      Open Apply Page
                      <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
                    </a>
                  </div>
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
                          variant="outline"
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleDecision(item.id, "approved")}
                        >
                          <Check className="mr-1.5 h-4 w-4" />
                          Approve Only
                        </Button>
                        <Button
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() =>
                            void handleDecision(
                              item.id,
                              "approved",
                              item.application_url
                            )
                          }
                        >
                          <ExternalLink className="mr-1.5 h-4 w-4" />
                          Approve &amp; Open Apply Page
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
                          Uncertain (Mark Unverified) &amp; Next
                        </Button>
                        <Button
                          size="sm"
                          disabled={busyId === item.id}
                          onClick={() => void handleSubmit(item.id, "submitted")}
                        >
                          <Send className="mr-1.5 h-4 w-4" />
                          Confirm Submitted &amp; Next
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