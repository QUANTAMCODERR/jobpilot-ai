"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bookmark,
  Building2,
  Check,
  ExternalLink,
  MapPin,
  Plus,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  TriangleAlert,
  X,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { prepareBatchApplications } from "@/services/applicationsService";
import {
  fetchDiscoveredJobs,
  fetchRecommendedMatches,
  importManualJob,
  runJobDiscovery,
  updateMatchStatus,
} from "@/services/jobsService";
import type { EditableMatchStatus, JobMatchItem, SearchRun } from "@/types/jobs";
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

async function loadJobsForMode(
  recommendedOnly: boolean,
  query?: string
): Promise<JobMatchItem[]> {
  const token = await getAccessToken();
  return recommendedOnly
    ? fetchRecommendedMatches(token)
    : fetchDiscoveredJobs(token, query);
}

export function JobsExplorer({
  recommendedOnly = false,
}: {
  recommendedOnly?: boolean;
}) {
  const [jobs, setJobs] = useState<JobMatchItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [isBatchPreparing, setIsBatchPreparing] = useState(false);
  const [busyJobId, setBusyJobId] = useState<string | null>(null);
  const [lastRun, setLastRun] = useState<SearchRun | null>(null);
  const [batchMessage, setBatchMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Manual import form state
  const [showManualForm, setShowManualForm] = useState(false);
  const [manualTitle, setManualTitle] = useState("");
  const [manualCompany, setManualCompany] = useState("");
  const [manualUrl, setManualUrl] = useState("");
  const [manualLocation, setManualLocation] = useState("India");
  const [manualIsRemote, setManualIsRemote] = useState(false);
  const [manualDescription, setManualDescription] = useState("");
  const [isImporting, setIsImporting] = useState(false);

  useEffect(() => {
    let active = true;

    loadJobsForMode(recommendedOnly)
      .then((data) => {
        if (!active) return;
        setJobs(data);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load job matches."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [recommendedOnly]);

  async function handleRefresh(query?: string) {
    setIsLoading(true);
    setError(null);
    try {
      const data = await loadJobsForMode(recommendedOnly, query);
      setJobs(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load job matches."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleDiscover() {
    setIsDiscovering(true);
    setError(null);
    setBatchMessage(null);
    try {
      const token = await getAccessToken();
      const result = await runJobDiscovery(token);
      setLastRun(result.search_run);
      const refreshed = recommendedOnly
        ? result.matches.filter(
            (m) => m.is_recommended && m.status !== "dismissed"
          )
        : result.matches;
      setJobs(refreshed);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Job discovery run failed."
      );
    } finally {
      setIsDiscovering(false);
    }
  }

  async function handleBatchPrepare() {
    setIsBatchPreparing(true);
    setError(null);
    setBatchMessage(null);
    try {
      const token = await getAccessToken();
      const res = await prepareBatchApplications(token, 10);
      setBatchMessage(
        `Prepared ${res.prepared_count} recommended applications into Pending Approvals` +
          (res.skipped_duplicates > 0
            ? ` (skipped ${res.skipped_duplicates} already-submitted duplicates).`
            : ".")
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to batch prepare applications."
      );
    } finally {
      setIsBatchPreparing(false);
    }
  }

  async function handleManualImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsImporting(true);
    try {
      const token = await getAccessToken();
      const created = await importManualJob(token, {
        title: manualTitle,
        company: manualCompany,
        application_url: manualUrl,
        location: manualLocation,
        is_remote: manualIsRemote,
        description: manualDescription,
      });
      setJobs((prev) => {
        const filtered = prev.filter((item) => item.job_id !== created.job_id);
        return [created, ...filtered];
      });
      setManualTitle("");
      setManualCompany("");
      setManualUrl("");
      setManualDescription("");
      setShowManualForm(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to import job.");
    } finally {
      setIsImporting(false);
    }
  }

  async function handleStatusChange(jobId: string, status: EditableMatchStatus) {
    setBusyJobId(jobId);
    setError(null);
    try {
      const token = await getAccessToken();
      const updated = await updateMatchStatus(token, jobId, status);
      setJobs((prev) => {
        if (recommendedOnly && status === "dismissed") {
          return prev.filter((item) => item.job_id !== jobId);
        }
        return prev.map((item) => (item.job_id === jobId ? updated : item));
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update job status."
      );
    } finally {
      setBusyJobId(null);
    }
  }

  const visibleJobs = searchQuery.trim()
    ? jobs.filter(
        (j) =>
          j.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
          j.company.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : jobs;

  const hasRecommended = jobs.some((j) => j.is_recommended);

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
            onClick={() => void handleRefresh(searchQuery)}
          >
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
            Retry
          </Button>
        </div>
      )}

      {batchMessage && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted p-4 text-sm text-foreground"
        >
          <div className="flex items-center gap-2">
            <Check className="h-4 w-4 shrink-0" />
            <span>{batchMessage}</span>
          </div>
          <Link
            href="/approvals"
            className={buttonVariants({ variant: "default", size: "sm" })}
          >
            Open Guided Apply Queue
            <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
          </Link>
        </div>
      )}

      {/* Action Bar */}
      <Card>
        <CardContent className="flex flex-col gap-4 pt-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-muted-foreground" />
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by job title or company..."
              className="pl-9"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setShowManualForm((prev) => !prev)}
            >
              <Plus className="mr-1.5 h-4 w-4" />
              Import Job URL / JD
            </Button>
            {(recommendedOnly || hasRecommended) && (
              <Button
                variant="outline"
                size="sm"
                disabled={isBatchPreparing || !hasRecommended}
                onClick={() => void handleBatchPrepare()}
              >
                <Send className="mr-1.5 h-4 w-4" />
                {isBatchPreparing
                  ? "Preparing All..."
                  : "Prepare All Recommended"}
              </Button>
            )}
            <Button
              size="sm"
              disabled={isDiscovering}
              onClick={() => void handleDiscover()}
            >
              <Sparkles className="mr-1.5 h-4 w-4" />
              {isDiscovering ? "Scanning Sources..." : "Run Job Discovery"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Last Run Summary */}
      {lastRun && (
        <Card className="border-border bg-muted/30">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4 text-xs sm:text-sm">
            <div>
              <span className="font-semibold">Latest Scan:</span>{" "}
              <span className="capitalize">{lastRun.status}</span> • Processed{" "}
              <strong>{lastRun.unique_processed}</strong> unique eligible jobs
              (max 20) • Recommended (70%+):{" "}
              <strong>{lastRun.recommended_count}</strong>
            </div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(lastRun.source_results).map(([name, info]) => (
                <Badge key={name} variant="outline" className="text-xs">
                  {name}: {info.status} ({info.eligible_count})
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Manual Job Import Card */}
      {showManualForm && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Import Job Listing (LinkedIn / Naukri / Indeed / Company Site)
            </CardTitle>
            <CardDescription>
              Paste details from any job portal to score and evaluate it against
              your career profile without scraping restrictions.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleManualImport} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="m-title">Job Title</Label>
                  <Input
                    id="m-title"
                    value={manualTitle}
                    onChange={(e) => setManualTitle(e.target.value)}
                    placeholder="React Developer"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="m-company">Company</Label>
                  <Input
                    id="m-company"
                    value={manualCompany}
                    onChange={(e) => setManualCompany(e.target.value)}
                    placeholder="Tech Corp India"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="m-url">Application URL</Label>
                  <Input
                    id="m-url"
                    type="url"
                    value={manualUrl}
                    onChange={(e) => setManualUrl(e.target.value)}
                    placeholder="https://..."
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="m-location">Location</Label>
                  <Input
                    id="m-location"
                    value={manualLocation}
                    onChange={(e) => setManualLocation(e.target.value)}
                    placeholder="Pune, India"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={manualIsRemote}
                  onChange={(e) => setManualIsRemote(e.target.checked)}
                />
                Remote friendly
              </label>

              <div className="space-y-1.5">
                <Label htmlFor="m-desc">Job Description</Label>
                <textarea
                  id="m-desc"
                  rows={4}
                  value={manualDescription}
                  onChange={(e) => setManualDescription(e.target.value)}
                  placeholder="Paste full job description, required skills, and experience..."
                  className="w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
                  required
                />
              </div>

              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowManualForm(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" size="sm" disabled={isImporting}>
                  {isImporting ? "Scoring & Saving..." : "Import & Calculate Match"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Results List */}
      {isLoading ? (
        <div className="space-y-4">
          <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
          <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
        </div>
      ) : visibleJobs.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-sm font-medium">
              {recommendedOnly
                ? "No recommended jobs (70%+ match) found yet."
                : "No discovered jobs yet."}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Click &ldquo;Run Job Discovery&rdquo; to scan permitted sources or
              import a listing manually.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {visibleJobs.map((job) => (
            <Card key={job.job_id} className="border-border">
              <CardContent className="flex flex-col justify-between gap-4 pt-6 md:flex-row md:items-start">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={job.is_recommended ? "default" : "secondary"}
                    >
                      {job.total_score.toFixed(1)}% Match
                    </Badge>
                    {job.is_recommended && (
                      <Badge variant="outline">Recommended</Badge>
                    )}
                    <Badge variant="outline" className="uppercase">
                      {job.source_name}
                    </Badge>
                    {job.status !== "new" && (
                      <Badge variant="secondary" className="capitalize">
                        {job.status}
                      </Badge>
                    )}
                  </div>

                  <h3 className="text-lg font-semibold">
                    <Link
                      href={`/jobs/${job.job_id}`}
                      className="hover:underline"
                    >
                      {job.title}
                    </Link>
                  </h3>

                  <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1">
                      <Building2 className="h-3.5 w-3.5" />
                      {job.company}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" />
                      {job.location || (job.is_remote ? "Remote" : "Location N/A")}
                    </span>
                    {job.min_experience !== null && (
                      <span>Exp: {job.min_experience}+ yrs</span>
                    )}
                  </div>

                  {job.matched_skills.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <span className="text-xs text-muted-foreground">
                        Matched:
                      </span>
                      {job.matched_skills.slice(0, 6).map((skill) => (
                        <Badge key={skill} variant="secondary">
                          {skill}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button
                    variant={job.status === "saved" ? "default" : "outline"}
                    size="sm"
                    disabled={busyJobId === job.job_id}
                    onClick={() =>
                      void handleStatusChange(
                        job.job_id,
                        job.status === "saved" ? "new" : "saved"
                      )
                    }
                  >
                    <Bookmark className="mr-1 h-3.5 w-3.5" />
                    {job.status === "saved" ? "Saved" : "Save"}
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busyJobId === job.job_id}
                    onClick={() => void handleStatusChange(job.job_id, "dismissed")}
                  >
                    <X className="mr-1 h-3.5 w-3.5" />
                    Dismiss
                  </Button>
                  <a
                    href={job.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonVariants({ variant: "outline", size: "sm" })}
                  >
                    Apply URL
                    <ExternalLink className="ml-1 h-3.5 w-3.5" />
                  </a>
                  <Link
                    href={`/jobs/${job.job_id}`}
                    className={buttonVariants({ variant: "default", size: "sm" })}
                  >
                    Details
                    <ArrowRight className="ml-1 h-3.5 w-3.5" />
                  </Link>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}