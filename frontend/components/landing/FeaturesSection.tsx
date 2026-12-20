import {
  Eye,
  FileText,
  Search,
  ShieldCheck,
  Target,
  TrendingUp,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const workflowSteps = [
  {
    step: "01",
    title: "Resume Parsing & Editable Profile",
    description:
      "Upload PDF or DOCX resumes. Extract skills, projects, internships, and experience into an editable career profile.",
    icon: FileText,
  },
  {
    step: "02",
    title: "Multi-Source Job Discovery",
    description:
      "Scans supported job sources daily at 9:00 AM IST, filters expired or duplicate listings, and processes up to 20 unique jobs.",
    icon: Search,
  },
  {
    step: "03",
    title: "Weighted AI Match Scoring",
    description:
      "Scores relevance transparently using M = 0.35S + 0.25E + 0.20R + 0.10Q + 0.10L and recommends roles at 70% or higher.",
    icon: Target,
  },
  {
    step: "04",
    title: "Resume Studio & Cover Letters",
    description:
      "Tailors ATS-friendly resumes and personalized cover letters per job description while preserving 100% factual accuracy.",
    icon: TrendingUp,
  },
  {
    step: "05",
    title: "Preview & Explicit Approval",
    description:
      "Inspect every prepared form, resume, and cover letter before submission. The backend blocks any unapproved submission.",
    icon: ShieldCheck,
  },
  {
    step: "06",
    title: "Application & Agent Tracking",
    description:
      "Monitor pending approvals, applied roles, interview stages, and real-time AI agent execution logs in one dashboard.",
    icon: Eye,
  },
];

export function FeaturesSection() {
  return (
    <section id="features" className="py-16 sm:py-20">
      <div id="how-it-works" className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            End-to-End Workflow
          </p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">
            From Resume Upload to Approved Submission
          </h2>
          <p className="mt-3 text-sm text-muted-foreground sm:text-base">
            Designed to remove repetitive manual searching while keeping total
            transparency and final decision-making in your hands.
          </p>
        </div>

        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {workflowSteps.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.step} className="border-border/80">
                <CardHeader className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-muted text-foreground">
                      <Icon className="h-4 w-4" />
                    </span>
                    <span className="font-mono text-xs font-semibold text-muted-foreground">
                      STEP {item.step}
                    </span>
                  </div>
                  <CardTitle className="text-base">{item.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <CardDescription className="text-sm leading-relaxed">
                    {item.description}
                  </CardDescription>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </section>
  );
}