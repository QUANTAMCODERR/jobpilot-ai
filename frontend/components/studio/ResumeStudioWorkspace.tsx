"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  Check,
  Download,
  FileText,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TriangleAlert,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { fetchDiscoveredJobs } from "@/services/jobsService";
import {
  downloadAtsPdf,
  fetchStudioBundle,
  generateStudioBundle,
  saveCoverLetter,
  saveTailoredResume,
} from "@/services/studioService";
import type { JobMatchItem } from "@/types/jobs";
import type {
  StudioBundle,
  TailoredExperienceItem,
  TailoredProjectItem,
} from "@/types/studio";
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

async function fetchInitialWorkspace(initialJobId?: string): Promise<{
  jobs: JobMatchItem[];
  selectedJobId: string;
  bundle: StudioBundle | null;
}> {
  const token = await getAccessToken();
  const jobs = await fetchDiscoveredJobs(token);
  const resolvedId =
    initialJobId && jobs.some((j) => j.job_id === initialJobId)
      ? initialJobId
      : jobs[0]?.job_id || "";

  if (!resolvedId) {
    return { jobs, selectedJobId: "", bundle: null };
  }

  const bundle = await fetchStudioBundle(token, resolvedId);
  return { jobs, selectedJobId: resolvedId, bundle };
}

export function ResumeStudioWorkspace({
  initialJobId,
}: {
  initialJobId?: string;
}) {
  const [jobs, setJobs] = useState<JobMatchItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(initialJobId || "");
  const [bundle, setBundle] = useState<StudioBundle | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSavingResume, setIsSavingResume] = useState(false);
  const [isSavingLetter, setIsSavingLetter] = useState(false);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Editable tailored resume state
  const [headline, setHeadline] = useState("");
  const [tailoredSummary, setTailoredSummary] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [experience, setExperience] = useState<TailoredExperienceItem[]>([]);
  const [projects, setProjects] = useState<TailoredProjectItem[]>([]);

  // Editable cover letter state
  const [subjectLine, setSubjectLine] = useState("");
  const [coverLetterContent, setCoverLetterContent] = useState("");

  function applyBundle(data: StudioBundle | null) {
    setBundle(data);
    if (data?.tailored_resume) {
      setHeadline(data.tailored_resume.headline ?? "");
      setTailoredSummary(data.tailored_resume.tailored_summary ?? "");
      setSkillsText(data.tailored_resume.highlighted_skills.join(", "));
      setExperience(data.tailored_resume.tailored_experience);
      setProjects(data.tailored_resume.tailored_projects);
    } else {
      setHeadline("");
      setTailoredSummary("");
      setSkillsText("");
      setExperience([]);
      setProjects([]);
    }

    if (data?.cover_letter) {
      setSubjectLine(data.cover_letter.subject_line ?? "");
      setCoverLetterContent(data.cover_letter.content);
    } else {
      setSubjectLine("");
      setCoverLetterContent("");
    }
  }

  useEffect(() => {
    let active = true;

    fetchInitialWorkspace(initialJobId)
      .then((res) => {
        if (!active) return;
        setJobs(res.jobs);
        setSelectedJobId(res.selectedJobId);
        applyBundle(res.bundle);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load Resume Studio."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [initialJobId]);

  async function handleSelectJob(newJobId: string) {
    setSelectedJobId(newJobId);
    setError(null);
    setStatusMessage(null);
    if (!newJobId) {
      applyBundle(null);
      return;
    }

    setIsLoading(true);
    try {
      const token = await getAccessToken();
      const data = await fetchStudioBundle(token, newJobId);
      applyBundle(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load job materials."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleGenerate() {
    if (!selectedJobId) return;
    setIsGenerating(true);
    setError(null);
    setStatusMessage(null);
    try {
      const token = await getAccessToken();
      const generated = await generateStudioBundle(token, selectedJobId);
      applyBundle(generated);
      setStatusMessage(
        `Tailored resume & cover letter generated (${generated.tailored_resume?.generation_method || "deterministic"}). Review and approve below.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to generate materials."
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSaveResume(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedJobId) return;
    setIsSavingResume(true);
    setError(null);
    setStatusMessage(null);
    try {
      const token = await getAccessToken();
      const highlightedSkills = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

      const updated = await saveTailoredResume(token, selectedJobId, {
        headline: headline.trim() || null,
        tailored_summary: tailoredSummary.trim() || null,
        highlighted_skills: highlightedSkills,
        tailored_experience: experience,
        tailored_projects: projects,
        is_user_approved: true,
      });

      setBundle((prev) =>
        prev ? { ...prev, tailored_resume: updated } : prev
      );
      setStatusMessage("Tailored resume saved and approved!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save tailored resume."
      );
    } finally {
      setIsSavingResume(false);
    }
  }

  async function handleSaveCoverLetter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedJobId) return;
    setIsSavingLetter(true);
    setError(null);
    setStatusMessage(null);
    try {
      const token = await getAccessToken();
      const updated = await saveCoverLetter(token, selectedJobId, {
        subject_line: subjectLine.trim() || null,
        content: coverLetterContent,
        is_user_approved: true,
      });

      setBundle((prev) => (prev ? { ...prev, cover_letter: updated } : prev));
      setStatusMessage("Cover letter saved and approved!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save cover letter."
      );
    } finally {
      setIsSavingLetter(false);
    }
  }

  async function handleDownloadPdf() {
    if (!selectedJobId) return;
    setIsDownloadingPdf(true);
    setError(null);
    try {
      const token = await getAccessToken();
      const blob = await downloadAtsPdf(token, selectedJobId);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "JobPilot_ATS_Resume.pdf";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to download ATS PDF."
      );
    } finally {
      setIsDownloadingPdf(false);
    }
  }

  if (isLoading && jobs.length === 0) {
    return (
      <div className="space-y-4">
        <div className="h-32 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-64 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
    );
  }

  if (jobs.length === 0) {
    return (
      <Card>
        <CardContent className="space-y-3 py-12 text-center">
          <FileText className="mx-auto h-7 w-7 text-muted-foreground" />
          <p className="text-sm font-medium">No discovered jobs available yet.</p>
          <p className="text-xs text-muted-foreground">
            Run Job Discovery or import a job on the Jobs page first, then come
            back to tailor your resume and cover letter.
          </p>
          <Link href="/jobs" className={buttonVariants({ size: "sm" })}>
            Go to Jobs Page
          </Link>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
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

      {/* Job Selector & Generate Action */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-lg">Select Target Job</CardTitle>
              <CardDescription>
                Tailors strictly from your verified Career Profile — never
                fabricates unverified skills or experience.
              </CardDescription>
            </div>
            <Badge variant="outline" className="gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5" />
              Factual Guardrail Active
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1.5">
            <Label htmlFor="studio-job-select">Target Job</Label>
            <select
              id="studio-job-select"
              value={selectedJobId}
              onChange={(e) => void handleSelectJob(e.target.value)}
              disabled={isGenerating}
              className="h-9 w-full rounded-lg border border-input bg-background px-3 text-sm"
            >
              {jobs.map((job) => (
                <option key={job.job_id} value={job.job_id}>
                  {job.title} — {job.company} ({job.total_score.toFixed(0)}% Match)
                </option>
              ))}
            </select>
          </div>

          <Button
            onClick={() => void handleGenerate()}
            disabled={!selectedJobId || isGenerating}
          >
            {bundle?.tailored_resume ? (
              <RefreshCw className="mr-1.5 h-4 w-4" />
            ) : (
              <Sparkles className="mr-1.5 h-4 w-4" />
            )}
            {isGenerating
              ? "Tailoring..."
              : bundle?.tailored_resume
                ? "Regenerate Materials"
                : "Tailor Resume & Cover Letter"}
          </Button>
        </CardContent>
      </Card>

      {bundle?.tailored_resume && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Tailored Resume Editor */}
          <Card>
            <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="text-lg">Tailored ATS Resume</CardTitle>
                <CardDescription>
                  Method: {bundle.tailored_resume.generation_method} • Matched{" "}
                  {bundle.tailored_resume.ats_keywords_matched.length} ATS
                  keywords
                </CardDescription>
              </div>
              <Badge
                variant={
                  bundle.tailored_resume.is_user_approved
                    ? "default"
                    : "secondary"
                }
              >
                {bundle.tailored_resume.is_user_approved
                  ? "Approved"
                  : "Review Needed"}
              </Badge>
            </CardHeader>

            <CardContent>
              <form onSubmit={handleSaveResume} className="space-y-4">
                {bundle.tailored_resume.ats_keywords_matched.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs font-medium text-muted-foreground">
                      ATS Matched:
                    </span>
                    {bundle.tailored_resume.ats_keywords_matched.map((kw) => (
                      <Badge key={kw} variant="secondary">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                )}

                <div className="space-y-1.5">
                  <Label htmlFor="tr-headline">Target Headline</Label>
                  <Input
                    id="tr-headline"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tr-summary">Tailored Summary</Label>
                  <textarea
                    id="tr-summary"
                    rows={4}
                    value={tailoredSummary}
                    onChange={(e) => setTailoredSummary(e.target.value)}
                    className="w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tr-skills">
                    Highlighted Verified Skills (comma-separated)
                  </Label>
                  <Input
                    id="tr-skills"
                    value={skillsText}
                    onChange={(e) => setSkillsText(e.target.value)}
                  />
                </div>

                {projects.length > 0 && (
                  <div className="space-y-2">
                    <Label>Prioritized Projects ({projects.length})</Label>
                    {projects.map((proj, idx) => (
                      <div
                        key={`tp-${idx}`}
                        className="space-y-1 rounded-md border border-border p-2.5 text-xs"
                      >
                        <p className="font-semibold">{proj.title}</p>
                        <p className="text-muted-foreground">
                          {proj.tech_stack.join(", ")}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={isDownloadingPdf}
                    onClick={() => void handleDownloadPdf()}
                  >
                    <Download className="mr-1.5 h-4 w-4" />
                    {isDownloadingPdf ? "Generating PDF..." : "Download ATS PDF"}
                  </Button>
                  <Button type="submit" size="sm" disabled={isSavingResume}>
                    <Check className="mr-1.5 h-4 w-4" />
                    {isSavingResume
                      ? "Saving..."
                      : "Save & Approve Resume"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {/* Cover Letter Editor */}
          {bundle.cover_letter && (
            <Card>
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="text-lg">
                    Personalized Cover Letter
                  </CardTitle>
                  <CardDescription>
                    Tailored for {bundle.job_title} at {bundle.company}
                  </CardDescription>
                </div>
                <Badge
                  variant={
                    bundle.cover_letter.is_user_approved
                      ? "default"
                      : "secondary"
                  }
                >
                  {bundle.cover_letter.is_user_approved
                    ? "Approved"
                    : "Review Needed"}
                </Badge>
              </CardHeader>

              <CardContent>
                <form onSubmit={handleSaveCoverLetter} className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="cl-subject">Subject Line</Label>
                    <Input
                      id="cl-subject"
                      value={subjectLine}
                      onChange={(e) => setSubjectLine(e.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="cl-content">Cover Letter Content</Label>
                    <textarea
                      id="cl-content"
                      rows={13}
                      value={coverLetterContent}
                      onChange={(e) => setCoverLetterContent(e.target.value)}
                      required
                      className="w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm leading-relaxed outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
                    />
                  </div>

                  <div className="flex justify-end pt-2">
                    <Button type="submit" size="sm" disabled={isSavingLetter}>
                      <Check className="mr-1.5 h-4 w-4" />
                      {isSavingLetter
                        ? "Saving..."
                        : "Save & Approve Cover Letter"}
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}