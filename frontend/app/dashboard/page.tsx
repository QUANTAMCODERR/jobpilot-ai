import { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import {
  ArrowRight,
  Clock,
  FileText,
  Search,
  ShieldCheck,
} from "lucide-react";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { ProfileCard } from "@/components/dashboard/ProfileCard";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Dashboard",
  description: "Your JobPilot AI workspace.",
};

function DashboardSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-64 animate-pulse rounded-xl border border-border bg-muted/40" />
      <div className="grid gap-5 md:grid-cols-3">
        <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
    </div>
  );
}

async function DashboardContent() {
  await connection();

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/login");
  }

  const fullName =
    (user.user_metadata?.full_name as string | undefined)?.trim() ||
    user.email ||
    "User";

  return (
    <div className="min-h-screen bg-muted/20">
      <WorkspaceHeader userEmail={user.email} activeTab="dashboard" />

      <main className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">
              Welcome, {fullName}
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage your career profile, resume parsing, job discovery, and
              human-approved applications below.
            </p>
          </div>
          <Badge variant="outline" className="w-fit gap-1.5 px-3 py-1">
            <ShieldCheck className="h-3.5 w-3.5" />
            Approval Mode: User Required
          </Badge>
        </div>

        <ProfileCard />

        <div className="grid gap-5 md:grid-cols-3">
          <Card className="flex flex-col justify-between">
            <CardHeader className="space-y-2">
              <div className="flex items-center justify-between">
                <FileText className="h-5 w-5 text-foreground" />
                <Badge>Ready</Badge>
              </div>
              <CardTitle className="text-base">Resume &amp; Parsing</CardTitle>
              <CardDescription>
                Upload PDF or DOCX resumes and review your extracted career
                profile.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/resume"
                className={buttonVariants({ variant: "default", size: "sm" })}
              >
                Open Resume Manager
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
              </Link>
            </CardContent>
          </Card>

          <Card className="flex flex-col justify-between">
            <CardHeader className="space-y-2">
              <div className="flex items-center justify-between">
                <Search className="h-5 w-5 text-foreground" />
                <Badge>Ready</Badge>
              </div>
              <CardTitle className="text-base">
                Job Discovery &amp; Matching
              </CardTitle>
              <CardDescription>
                Targets Frontend, MERN, and React roles across India &amp; Remote
                (70%+ match).
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              <Link
                href="/jobs"
                className={buttonVariants({ variant: "default", size: "sm" })}
              >
                Explore Jobs
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
              </Link>
              <Link
                href="/recommended"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                70%+ Matches
              </Link>
            </CardContent>
          </Card>

          <Card className="flex flex-col justify-between">
            <CardHeader className="space-y-2">
              <div className="flex items-center justify-between">
                <Clock className="h-5 w-5 text-foreground" />
                <Badge>Ready</Badge>
              </div>
              <CardTitle className="text-base">
                Approvals &amp; Tracker
              </CardTitle>
              <CardDescription>
                Review prepared applications, approve before submission, and
                track outcomes.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              <Link
                href="/approvals"
                className={buttonVariants({ variant: "default", size: "sm" })}
              >
                Pending Approvals
              </Link>
              <Link
                href="/applications"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                Tracker
              </Link>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense fallback={<DashboardSkeleton />}>
      <DashboardContent />
    </Suspense>
  );
}