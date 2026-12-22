"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  Bookmark,
  Building2,
  ExternalLink,
  MapPin,
  RefreshCw,
  Send,
  Sparkles,
  Target,
  TriangleAlert,
  X,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { prepareApplication } from "@/services/applicationsService";
import { fetchJobDetail, updateMatchStatus } from "@/services/jobsService";
import type { EditableMatchStatus, JobDetail } from "@/types/jobs";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

async function loadJobById(jobId: string): Promise<JobDetail> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session?.access_token) {
    throw new Error("Session expired. Please sign in again.");
  }

  return fetchJobDetail(session.access_token, jobId);
}

export function JobDetailView({ jobId }: { jobId: string }) {
  const router = useRouter();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isPreparing, setIsPreparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    loadJobById(jobId)
      .then((data) => {
        if (!active) return;
        setJob(data);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load job details."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [jobId]);

  async function handleRetry() {
    setIsLoading(true);
    setError(null);
    try {
      const data = await loadJobById(jobId);
      setJob(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load job details."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleStatusChange(status: EditableMatchStatus) {
    if (!job) return;
    setIsUpdating(true);
    setError(null);
    try {
      const supabase = createClient();
      const {
        data: { session },
      } = await supabase.auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Please sign in again.");
        return;
      }
      const updated = await updateMatchStatus(
        session.access_token,
        job.job_id,
        status
      );
      setJob((prev) => (prev ? { ...prev, status: updated.status } : prev));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update job status."
      );
    } finally {
      setIsUpdating(false);
    }
  }

  async function handlePrepareApplication() {
    if (!job) return;
    setIsPreparing(true);
    setError(null);
    try {
      const supabase = createClient();
      const {
        data: { session },
      } = await supabase.auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Please sign in again.");
        return;
      }
      await prepareApplication(session.access_token, job.job_id);
      router.push("/approvals");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to prepare application."
      );
    } finally {
      setIsPreparing(false);
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-64 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
    );
  }

  if (error && !job) {
    return (
      <Card>
        <CardContent className="space-y-3 py-8 text-center">
          <TriangleAlert className="mx-auto h-6 w-6 text-destructive" />
          <p className="text-sm font-medium text-destructive">{error}</p>
          <div className="flex justify-center gap-2">
            <Button variant="outline" size="sm" onClick={() => void handleRetry()}>
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              Retry
            </Button>
            <Link href="/jobs" className={buttonVariants({ size: "sm" })}>
              Back to Jobs
            </Link>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!job) return null;

  const scoreMetrics = [
    { label: "Skills (35%)", value: job.skills_score },
    { label: "Experience (25%)", value: job.experience_score },
    { label: "Role Relevance (20%)", value: job.role_score },
    { label: "Education (10%)", value: job.education_score },
    { label: "Location (10%)", value: job.location_score },
  ];

  return (
    <div className="space-y-6">
      <div>
        <Link
          href="/jobs"
          className={buttonVariants({ variant: "ghost", size: "xs" })}
        >
          <ArrowLeft className="mr-1 h-3.5 w-3.5" />
          Back to Discovered Jobs
        </Link>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive"
        >
          <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Header Card */}
      <Card>
        <CardHeader className="flex flex-col justify-between gap-4 md:flex-row md:items-start">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={job.is_recommended ? "default" : "secondary"}>
                {job.total_score.toFixed(1)}% Weighted Match
              </Badge>
              {job.is_recommended && (
                <Badge variant="outline">Recommended (70%+)</Badge>
              )}
              <Badge variant="outline" className="uppercase">
                {job.source_name}
              </Badge>
            </div>
            <CardTitle className="text-2xl">{job.title}</CardTitle>
            <CardDescription className="flex flex-wrap items-center gap-4 text-sm">
              <span className="inline-flex items-center gap-1">
                <Building2 className="h-4 w-4" />
                {job.company}
              </span>
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-4 w-4" />
                {job.location || (job.is_remote ? "Remote" : "Location N/A")}
              </span>
              {job.salary_text && <span>Salary: {job.salary_text}</span>}
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={job.status === "saved" ? "default" : "outline"}
              size="sm"
              disabled={isUpdating}
              onClick={() =>
                void handleStatusChange(
                  job.status === "saved" ? "new" : "saved"
                )
              }
            >
              <Bookmark className="mr-1.5 h-3.5 w-3.5" />
              {job.status === "saved" ? "Saved" : "Save"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={isUpdating}
              onClick={() => void handleStatusChange("dismissed")}
            >
              <X className="mr-1.5 h-3.5 w-3.5" />
              Dismiss
            </Button>
            <Link
              href={`/resume-studio?jobId=${job.job_id}`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <Sparkles className="mr-1.5 h-3.5 w-3.5" />
              Tailor in Studio
            </Link>
            <Button
              size="sm"
              disabled={isPreparing}
              onClick={() => void handlePrepareApplication()}
            >
              <Send className="mr-1.5 h-3.5 w-3.5" />
              {isPreparing ? "Preparing..." : "Prepare Application"}
            </Button>
            <a
              href={job.application_url}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Original Listing
              <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
            </a>
          </div>
        </CardHeader>
      </Card>

      {/* Weighted Match Breakdown */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Target className="h-4 w-4 text-muted-foreground" />
            <CardTitle className="text-lg">
              Weighted Match Breakdown (0.35S + 0.25E + 0.20R + 0.10Q + 0.10L)
            </CardTitle>
          </div>
          <CardDescription>
            Match score is a relevance estimate, not a probability of getting
            hired.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {scoreMetrics.map((metric) => (
              <div
                key={metric.label}
                className="space-y-1.5 rounded-lg border border-border p-3"
              >
                <p className="text-xs text-muted-foreground">{metric.label}</p>
                <p className="text-xl font-bold">{metric.value.toFixed(0)}%</p>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full bg-primary"
                    style={{ width: `${Math.min(100, Math.max(0, metric.value))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2 rounded-lg border border-border p-3">
              <p className="text-xs font-semibold uppercase text-muted-foreground">
                Matched Skills ({job.matched_skills.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {job.matched_skills.length > 0 ? (
                  job.matched_skills.map((skill) => (
                    <Badge key={skill} variant="secondary">
                      {skill}
                    </Badge>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">
                    None matched yet.
                  </span>
                )}
              </div>
            </div>

            <div className="space-y-2 rounded-lg border border-border p-3">
              <p className="text-xs font-semibold uppercase text-muted-foreground">
                Missing / Unmatched JD Skills ({job.missing_skills.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {job.missing_skills.length > 0 ? (
                  job.missing_skills.map((skill) => (
                    <Badge key={skill} variant="outline">
                      {skill}
                    </Badge>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">
                    No missing skills detected.
                  </span>
                )}
              </div>
            </div>
          </div>

          {job.unknown_factors.length > 0 && (
            <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs text-muted-foreground">
              <span className="font-semibold text-foreground">
                Honest Unknown Factors:
              </span>{" "}
              {job.unknown_factors.join(", ")} (missing fields are scored
              neutrally instead of assuming 100%).
            </div>
          )}
        </CardContent>
      </Card>

      {/* Job Description */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Job Description</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="whitespace-pre-wrap text-sm leading-relaxed text-muted-foreground">
            {job.description}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}