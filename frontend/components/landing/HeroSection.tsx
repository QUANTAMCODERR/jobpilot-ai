import Link from "next/link";
import {
  ArrowRight,
  Check,
  Clock,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function HeroSection() {
  return (
    <section className="border-b border-border/60 bg-gradient-to-b from-muted/40 to-background">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 sm:px-6 md:py-24 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <Badge variant="secondary" className="gap-1.5 px-3 py-1 text-xs">
            <Sparkles className="h-3.5 w-3.5" />
            6 LangGraph AI Agents • Human-in-the-Loop Control
          </Badge>

          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl lg:text-6xl">
            Automate the Job Hunt.{" "}
            <span className="text-muted-foreground">
              Approve Every Application.
            </span>
          </h1>

          <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
            Upload your resume once. JobPilot AI discovers relevant roles across
            India &amp; Remote, scores each match transparently, tailors your
            resume without fabricating experience, and waits for your explicit
            approval before submitting.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/signup"
              className={cn(
                buttonVariants({ variant: "default", size: "lg" }),
                "px-5"
              )}
            >
              Get Started Free
              <ArrowRight className="ml-1.5 h-4 w-4" />
            </Link>
            <Link
              href="#how-it-works"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "px-5"
              )}
            >
              See How It Works
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs text-muted-foreground sm:text-sm">
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-4 w-4 text-foreground" />
              70%+ Match Threshold
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Clock className="h-4 w-4 text-foreground" />
              Daily 9:00 AM IST Scan
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-foreground" />
              No Auto-Submit Without Approval
            </span>
          </div>
        </div>

        <div className="lg:col-span-5">
          <Card className="border-border shadow-md">
            <CardHeader className="space-y-2 border-b border-border/60 pb-4">
              <div className="flex items-center justify-between gap-2">
                <Badge variant="outline" className="text-xs">
                  Sample Workflow Preview
                </Badge>
                <Badge variant="secondary" className="text-xs">
                  Awaiting Approval
                </Badge>
              </div>
              <CardTitle className="text-lg">
                Frontend / MERN Stack Developer
              </CardTitle>
              <CardDescription>
                India / Remote • Daily Top Match (Max 20/day)
              </CardDescription>
            </CardHeader>

            <CardContent className="space-y-4 pt-5">
              <div className="flex items-center justify-between rounded-lg border border-border bg-muted/40 p-3">
                <div className="flex items-center gap-2 text-sm font-medium">
                  <Target className="h-4 w-4 text-foreground" />
                  <span>Weighted Match Score</span>
                </div>
                <span className="text-lg font-bold">86%</span>
              </div>

              <div className="space-y-2 text-xs text-muted-foreground">
                <div className="flex items-center justify-between">
                  <span>Skills (35%) &amp; Experience (25%)</span>
                  <span className="font-medium text-foreground">Verified</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Tailored ATS Resume &amp; Cover Letter</span>
                  <span className="font-medium text-foreground">Ready</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Submission Guardrail</span>
                  <span className="font-medium text-foreground">
                    Backend-Locked
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5 pt-2">
                <div className="rounded-md border border-border px-3 py-2 text-center text-xs font-medium text-muted-foreground">
                  Review Materials
                </div>
                <div className="rounded-md bg-primary px-3 py-2 text-center text-xs font-medium text-primary-foreground">
                  Approve &amp; Submit
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </section>
  );
}