import { Bot } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const agents = [
  {
    name: "Resume Agent",
    role: "Extraction & Structuring",
    detail:
      "Parses PDF/DOCX files using PyMuPDF and python-docx to build a clean, user-editable career profile.",
  },
  {
    name: "Job Search Agent",
    role: "Discovery & Normalization",
    detail:
      "Collects roles from permitted sources independently so one unavailable source never blocks the rest.",
  },
  {
    name: "Matching Agent",
    role: "Relevance Scoring",
    detail:
      "Evaluates skills, experience, role relevance, education, and location with unknown fields treated honestly.",
  },
  {
    name: "Resume Studio Agent",
    role: "ATS Tailoring",
    detail:
      "Reorders and sharpens bullet points to match job descriptions without inventing skills or achievements.",
  },
  {
    name: "Application Agent",
    role: "Assisted Preparation",
    detail:
      "Prepares application fields and Playwright previews, then pauses until you explicitly approve.",
  },
  {
    name: "Tracking Agent",
    role: "Lifecycle & Summaries",
    detail:
      "Tracks approvals, submitted statuses, interviews, follow-ups, and daily job-search digests.",
  },
];

export function AgentsSection() {
  return (
    <section
      id="agents"
      className="border-y border-border/60 bg-muted/30 py-16 sm:py-20"
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div className="max-w-2xl">
            <Badge variant="outline" className="mb-2">
              LangGraph Orchestration
            </Badge>
            <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
              Six Specialized AI Agents Working Together
            </h2>
          </div>
          <p className="max-w-md text-sm text-muted-foreground">
            Built cleanly inside a modular monolith with structured inputs,
            state persistence in PostgreSQL, and background workers via Redis +
            ARQ.
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {agents.map((agent) => (
            <Card key={agent.name} className="bg-background">
              <CardHeader className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <Bot className="h-4 w-4 text-muted-foreground" />
                  <span className="text-xs font-medium text-muted-foreground">
                    {agent.role}
                  </span>
                </div>
                <CardTitle className="text-base">{agent.name}</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription className="text-sm leading-relaxed">
                  {agent.detail}
                </CardDescription>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}