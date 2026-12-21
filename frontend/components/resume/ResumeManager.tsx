"use client";

import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  Check,
  Download,
  FileText,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  TriangleAlert,
  Upload,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import {
  deleteResumeById,
  fetchCareerProfile,
  fetchResumes,
  fetchSignedDownloadUrl,
  updateCareerProfile,
  uploadResumeFile,
} from "@/services/resumeService";
import type {
  CareerProfile,
  EducationItem,
  EmploymentType,
  ExperienceItem,
  ProjectItem,
  ResumeItem,
} from "@/types/resume";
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

const MAX_FILE_BYTES = 5 * 1024 * 1024;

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

async function fetchInitialResumeWorkspace(): Promise<{
  resumes: ResumeItem[];
  careerProfile: CareerProfile | null;
}> {
  const token = await getAccessToken();
  const [resumes, careerProfile] = await Promise.all([
    fetchResumes(token),
    fetchCareerProfile(token),
  ]);
  return { resumes, careerProfile };
}

function splitCommaList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function ResumeManager() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [busyResumeId, setBusyResumeId] = useState<string | null>(null);

  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isUserVerified, setIsUserVerified] = useState(false);
  const [hasCareerProfile, setHasCareerProfile] = useState(false);

  // Editable Career Profile fields
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [yearsOfExperience, setYearsOfExperience] = useState("");
  const [technologiesText, setTechnologiesText] = useState("");
  const [certificationsText, setCertificationsText] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [experience, setExperience] = useState<ExperienceItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [education, setEducation] = useState<EducationItem[]>([]);

  function populateCareerProfile(profile: CareerProfile | null) {
    if (!profile) {
      setHasCareerProfile(false);
      return;
    }
    setHasCareerProfile(true);
    setIsUserVerified(profile.is_user_verified);
    setFullName(profile.full_name ?? "");
    setEmail(profile.email ?? "");
    setPhone(profile.phone ?? "");
    setLocation(profile.location ?? "");
    setHeadline(profile.headline ?? "");
    setSummary(profile.summary ?? "");
    setYearsOfExperience(
      profile.years_of_experience !== null
        ? String(profile.years_of_experience)
        : ""
    );
    const mergedTech = Array.from(
      new Set([
        ...profile.technologies,
        ...profile.skills.map((s) => s.skill_name),
      ])
    );
    setTechnologiesText(mergedTech.join(", "));
    setCertificationsText(profile.certifications.join(", "));
    setLinkedinUrl(profile.linkedin_url ?? "");
    setGithubUrl(profile.github_url ?? "");
    setPortfolioUrl(profile.portfolio_url ?? "");
    setExperience(profile.experience);
    setProjects(profile.projects);
    setEducation(profile.education);
  }

  useEffect(() => {
    let active = true;

    fetchInitialResumeWorkspace()
      .then(({ resumes: loadedResumes, careerProfile }) => {
        if (!active) return;
        setResumes(loadedResumes);
        populateCareerProfile(careerProfile);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load resume workspace."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsInitialLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function handleRetry() {
    setIsInitialLoading(true);
    setError(null);
    try {
      const data = await fetchInitialResumeWorkspace();
      setResumes(data.resumes);
      populateCareerProfile(data.careerProfile);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load resume workspace."
      );
    } finally {
      setIsInitialLoading(false);
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    setError(null);
    setStatusMessage(null);
    const file = event.target.files?.[0] ?? null;
    if (!file) {
      setSelectedFile(null);
      return;
    }

    const lowerName = file.name.toLowerCase();
    if (!lowerName.endsWith(".pdf") && !lowerName.endsWith(".docx")) {
      setError("Please select a PDF (.pdf) or Word (.docx) file.");
      setSelectedFile(null);
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setError("File size must be 5 MB or smaller.");
      setSelectedFile(null);
      return;
    }

    setSelectedFile(file);
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile) {
      setError("Please select a PDF or DOCX resume to upload.");
      return;
    }

    setError(null);
    setStatusMessage(null);
    setIsUploading(true);
    try {
      const token = await getAccessToken();
      const result = await uploadResumeFile(token, selectedFile);
      const updatedList = await fetchResumes(token);
      setResumes(updatedList);
      populateCareerProfile(result.career_profile);
      setSelectedFile(null);
      setStatusMessage(
        `Resume uploaded and parsed (${result.extraction_method}). Please review and save your career profile below.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to upload resume."
      );
    } finally {
      setIsUploading(false);
    }
  }

  async function handleDownload(resumeId: string) {
    setError(null);
    setBusyResumeId(resumeId);
    try {
      const token = await getAccessToken();
      const { download_url } = await fetchSignedDownloadUrl(token, resumeId);
      window.open(download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to download resume."
      );
    } finally {
      setBusyResumeId(null);
    }
  }

  async function handleDelete(resumeId: string) {
    setError(null);
    setStatusMessage(null);
    setBusyResumeId(resumeId);
    try {
      const token = await getAccessToken();
      await deleteResumeById(token, resumeId);
      setResumes((prev) => prev.filter((item) => item.id !== resumeId));
      setStatusMessage("Resume removed from private storage.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete resume."
      );
    } finally {
      setBusyResumeId(null);
    }
  }

  async function handleSaveCareerProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setStatusMessage(null);

    let parsedYoe: number | null = null;
    if (yearsOfExperience.trim() !== "") {
      const numeric = Number(yearsOfExperience);
      if (Number.isNaN(numeric) || numeric < 0 || numeric > 60) {
        setError("Years of experience must be between 0 and 60.");
        return;
      }
      parsedYoe = numeric;
    }

    const techList = splitCommaList(technologiesText);
    const certList = splitCommaList(certificationsText);
    const cleanExperience = experience.filter(
      (item) => item.company.trim() && item.role_title.trim()
    );
    const cleanProjects = projects.filter((item) => item.title.trim());
    const cleanEducation = education.filter((item) => item.institution.trim());

    setIsSavingProfile(true);
    try {
      const token = await getAccessToken();
      const saved = await updateCareerProfile(token, {
        full_name: fullName.trim() || null,
        email: email.trim() || null,
        phone: phone.trim() || null,
        location: location.trim() || null,
        headline: headline.trim() || null,
        summary: summary.trim() || null,
        years_of_experience: parsedYoe,
        technologies: techList,
        certifications: certList,
        linkedin_url: linkedinUrl.trim() || null,
        github_url: githubUrl.trim() || null,
        portfolio_url: portfolioUrl.trim() || null,
        skills: techList.map((name) => ({ skill_name: name, category: "general" })),
        experience: cleanExperience,
        projects: cleanProjects,
        education: cleanEducation,
      });
      populateCareerProfile(saved);
      setStatusMessage("Structured career profile verified and saved!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save career profile."
      );
    } finally {
      setIsSavingProfile(false);
    }
  }

  if (isInitialLoading) {
    return (
      <div className="space-y-6">
        <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-72 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <div className="flex items-start gap-2">
            <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => void handleRetry()}>
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
            Reload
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

      {/* Upload Resume Card */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-lg">Upload Resume (PDF or DOCX)</CardTitle>
              <CardDescription>
                Stored in private Supabase Storage (max 5 MB). Public URLs are
                never exposed.
              </CardDescription>
            </div>
            <Badge variant="outline" className="gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5" />
              Private Storage
            </Badge>
          </div>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={handleUpload}
            className="flex flex-col gap-4 sm:flex-row sm:items-end"
          >
            <div className="flex-1 space-y-2">
              <Label htmlFor="resume-file">Select Resume File</Label>
              <Input
                id="resume-file"
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={handleFileChange}
                disabled={isUploading}
              />
            </div>
            <Button type="submit" disabled={isUploading || !selectedFile}>
              <Upload className="mr-1.5 h-4 w-4" />
              {isUploading ? "Uploading & Parsing..." : "Upload & Analyze"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Uploaded Resumes History */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Uploaded Resumes</CardTitle>
          <CardDescription>
            Download via temporary 60-second signed links or remove old files.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {resumes.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No resumes uploaded yet. Upload a PDF or DOCX above to extract your
              career profile.
            </p>
          ) : (
            <div className="space-y-3">
              {resumes.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col justify-between gap-3 rounded-lg border border-border p-3 sm:flex-row sm:items-center"
                >
                  <div className="flex items-start gap-3">
                    <FileText className="mt-0.5 h-5 w-5 text-muted-foreground" />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium">
                          {item.file_name}
                        </span>
                        <Badge variant="outline" className="uppercase">
                          {item.file_type}
                        </Badge>
                        {item.is_active && <Badge>Active</Badge>}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {Math.max(1, Math.round(item.file_size_bytes / 1024))} KB •{" "}
                        Status: {item.parse_status}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyResumeId === item.id}
                      onClick={() => void handleDownload(item.id)}
                    >
                      <Download className="mr-1.5 h-3.5 w-3.5" />
                      Download
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyResumeId === item.id}
                      onClick={() => void handleDelete(item.id)}
                    >
                      <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                      Delete
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Editable Structured Career Profile */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="text-lg">
              Extracted Career Profile (Editable)
            </CardTitle>
            <CardDescription>
              Review and correct extracted details before AI job matching and
              resume tailoring use them.
            </CardDescription>
          </div>
          {hasCareerProfile && (
            <Badge variant={isUserVerified ? "default" : "secondary"}>
              {isUserVerified ? "User Verified" : "Review & Save Needed"}
            </Badge>
          )}
        </CardHeader>

        <CardContent>
          <form onSubmit={handleSaveCareerProfile} className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="cp-name">Full Name</Label>
                <Input
                  id="cp-name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Tushar Gujjanwar"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-email">Email</Label>
                <Input
                  id="cp-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-phone">Phone</Label>
                <Input
                  id="cp-phone"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 98XXXXXXXX"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-location">Location</Label>
                <Input
                  id="cp-location"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="Pune, India"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-headline">Headline</Label>
                <Input
                  id="cp-headline"
                  value={headline}
                  onChange={(e) => setHeadline(e.target.value)}
                  placeholder="Frontend & MERN Stack Developer"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-yoe">Years of Experience</Label>
                <Input
                  id="cp-yoe"
                  type="number"
                  min="0"
                  max="60"
                  step="0.5"
                  value={yearsOfExperience}
                  onChange={(e) => setYearsOfExperience(e.target.value)}
                  placeholder="e.g. 1.0"
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="cp-summary">Professional Summary</Label>
              <textarea
                id="cp-summary"
                rows={3}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Brief factual summary of your skills and projects..."
                className="w-full rounded-lg border border-input bg-transparent px-3 py-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="cp-tech">
                  Skills &amp; Technologies (comma-separated)
                </Label>
                <Input
                  id="cp-tech"
                  value={technologiesText}
                  onChange={(e) => setTechnologiesText(e.target.value)}
                  placeholder="React, Next.js, TypeScript, Node.js, FastAPI, PostgreSQL"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-certs">
                  Certifications (comma-separated)
                </Label>
                <Input
                  id="cp-certs"
                  value={certificationsText}
                  onChange={(e) => setCertificationsText(e.target.value)}
                  placeholder="AWS Cloud Practitioner, ..."
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-2">
                <Label htmlFor="cp-linkedin">LinkedIn URL</Label>
                <Input
                  id="cp-linkedin"
                  value={linkedinUrl}
                  onChange={(e) => setLinkedinUrl(e.target.value)}
                  placeholder="https://linkedin.com/in/..."
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-github">GitHub URL</Label>
                <Input
                  id="cp-github"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  placeholder="https://github.com/..."
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cp-portfolio">Portfolio URL</Label>
                <Input
                  id="cp-portfolio"
                  value={portfolioUrl}
                  onChange={(e) => setPortfolioUrl(e.target.value)}
                  placeholder="https://..."
                />
              </div>
            </div>

            {/* Experience & Internships */}
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">
                  Work Experience &amp; Internships ({experience.length})
                </h3>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setExperience((prev) => [
                      ...prev,
                      {
                        company: "",
                        role_title: "",
                        employment_type: "internship",
                        location: null,
                        start_date: null,
                        end_date: null,
                        is_current: false,
                        highlights: [],
                      },
                    ])
                  }
                >
                  <Plus className="mr-1 h-3.5 w-3.5" />
                  Add Experience
                </Button>
              </div>

              {experience.map((exp, index) => (
                <div
                  key={`exp-${index}`}
                  className="space-y-3 rounded-lg border border-border p-3"
                >
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Input
                      placeholder="Company"
                      value={exp.company}
                      onChange={(e) =>
                        setExperience((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, company: e.target.value }
                              : item
                          )
                        )
                      }
                    />
                    <Input
                      placeholder="Role Title"
                      value={exp.role_title}
                      onChange={(e) =>
                        setExperience((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, role_title: e.target.value }
                              : item
                          )
                        )
                      }
                    />
                    <select
                      aria-label="Employment type"
                      value={exp.employment_type}
                      onChange={(e) =>
                        setExperience((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? {
                                  ...item,
                                  employment_type: e.target
                                    .value as EmploymentType,
                                }
                              : item
                          )
                        )
                      }
                      className="h-8 rounded-lg border border-input bg-background px-2.5 text-sm"
                    >
                      <option value="full_time">Full Time</option>
                      <option value="internship">Internship</option>
                      <option value="contract">Contract</option>
                      <option value="freelance">Freelance</option>
                    </select>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Input
                      placeholder="Start Date (e.g. Jan 2025)"
                      value={exp.start_date ?? ""}
                      onChange={(e) =>
                        setExperience((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, start_date: e.target.value || null }
                              : item
                          )
                        )
                      }
                    />
                    <Input
                      placeholder="End Date (e.g. Jun 2025 or Present)"
                      value={exp.end_date ?? ""}
                      onChange={(e) =>
                        setExperience((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, end_date: e.target.value || null }
                              : item
                          )
                        )
                      }
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setExperience((prev) =>
                          prev.filter((_, idx) => idx !== index)
                        )
                      }
                    >
                      <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                      Remove
                    </Button>
                  </div>
                </div>
              ))}
            </div>

            {/* Projects */}
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">
                  Projects ({projects.length})
                </h3>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setProjects((prev) => [
                      ...prev,
                      {
                        title: "",
                        description: null,
                        tech_stack: [],
                        highlights: [],
                        project_url: null,
                      },
                    ])
                  }
                >
                  <Plus className="mr-1 h-3.5 w-3.5" />
                  Add Project
                </Button>
              </div>

              {projects.map((proj, index) => (
                <div
                  key={`proj-${index}`}
                  className="space-y-3 rounded-lg border border-border p-3"
                >
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Input
                      placeholder="Project Title"
                      value={proj.title}
                      onChange={(e) =>
                        setProjects((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, title: e.target.value }
                              : item
                          )
                        )
                      }
                    />
                    <Input
                      placeholder="Tech Stack (comma-separated)"
                      value={proj.tech_stack.join(", ")}
                      onChange={(e) =>
                        setProjects((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? {
                                  ...item,
                                  tech_stack: splitCommaList(e.target.value),
                                }
                              : item
                          )
                        )
                      }
                    />
                  </div>
                  <div className="flex flex-col gap-3 sm:flex-row">
                    <Input
                      placeholder="Short description"
                      value={proj.description ?? ""}
                      onChange={(e) =>
                        setProjects((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, description: e.target.value || null }
                              : item
                          )
                        )
                      }
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setProjects((prev) =>
                          prev.filter((_, idx) => idx !== index)
                        )
                      }
                    >
                      <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                      Remove
                    </Button>
                  </div>
                </div>
              ))}
            </div>

            {/* Education */}
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold">
                  Education ({education.length})
                </h3>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setEducation((prev) => [
                      ...prev,
                      {
                        institution: "",
                        degree: null,
                        field_of_study: null,
                        start_year: null,
                        end_year: null,
                        grade: null,
                      },
                    ])
                  }
                >
                  <Plus className="mr-1 h-3.5 w-3.5" />
                  Add Education
                </Button>
              </div>

              {education.map((edu, index) => (
                <div
                  key={`edu-${index}`}
                  className="space-y-3 rounded-lg border border-border p-3"
                >
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Input
                      placeholder="Institution / University"
                      value={edu.institution}
                      onChange={(e) =>
                        setEducation((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, institution: e.target.value }
                              : item
                          )
                        )
                      }
                    />
                    <Input
                      placeholder="Degree (e.g. MCA)"
                      value={edu.degree ?? ""}
                      onChange={(e) =>
                        setEducation((prev) =>
                          prev.map((item, idx) =>
                            idx === index
                              ? { ...item, degree: e.target.value || null }
                              : item
                          )
                        )
                      }
                    />
                    <div className="flex gap-2">
                      <Input
                        placeholder="End Year (e.g. 2025)"
                        value={edu.end_year ?? ""}
                        onChange={(e) =>
                          setEducation((prev) =>
                            prev.map((item, idx) =>
                              idx === index
                                ? { ...item, end_year: e.target.value || null }
                                : item
                            )
                          )
                        }
                      />
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          setEducation((prev) =>
                            prev.filter((_, idx) => idx !== index)
                          )
                        }
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="flex justify-end border-t border-border pt-4">
              <Button type="submit" disabled={isSavingProfile}>
                <Check className="mr-1.5 h-4 w-4" />
                {isSavingProfile
                  ? "Saving Career Profile..."
                  : "Save Verified Career Profile"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}