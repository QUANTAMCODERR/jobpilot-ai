import Link from "next/link";
import { ArrowRight, Lock, ShieldCheck, Zap } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const safeguards = [
  {
    title: "Backend-Enforced Approval",
    description:
      "Every submission requires explicit authorization verified on the FastAPI backend — never just a frontend toggle.",
    icon: ShieldCheck,
  },
  {
    title: "Zero Fabrication & Honest Scoring",
    description:
      "Generated resumes never invent qualifications. Missing data is treated as unknown, and uncertain submissions are marked unverified.",
    icon: Lock,
  },
  {
    title: "Platform Compliance & Pause Control",
    description:
      "Never bypasses CAPTCHAs, OTPs, or anti-bot protections. Pause or resume daily 9:00 AM IST automation anytime.",
    icon: Zap,
  },
];

export function SafetySection() {
  return (
    <section id="safety" className="py-16 sm:py-20">
      <div className="mx-auto max-w-6xl space-y-12 px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Built-In Guardrails
          </p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">
            Automation You Can Actually Trust
          </h2>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {safeguards.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.title} className="border-border/80">
                <CardContent className="space-y-3 pt-6">
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-muted text-foreground">
                    <Icon className="h-4 w-4" />
                  </span>
                  <h3 className="font-semibold">{item.title}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {item.description}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>

        <Card className="border-border bg-muted/40">
          <CardContent className="flex flex-col items-start justify-between gap-6 p-8 sm:flex-row sm:items-center">
            <div className="space-y-2">
              <h3 className="text-2xl font-bold tracking-tight">
                Ready to let JobPilot AI prepare your daily matches?
              </h3>
              <p className="max-w-xl text-sm text-muted-foreground">
                Create your account, upload your resume, and review up to 20
                high-relevance roles every day with full control.
              </p>
            </div>
            <Link
              href="/signup"
              className={cn(
                buttonVariants({ variant: "default", size: "lg" }),
                "shrink-0 px-5"
              )}
            >
              Start Now
              <ArrowRight className="ml-1.5 h-4 w-4" />
            </Link>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}