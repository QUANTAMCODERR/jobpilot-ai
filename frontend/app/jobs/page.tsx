import { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { JobsExplorer } from "@/components/jobs/JobsExplorer";
import { buttonVariants } from "@/components/ui/button";

export const metadata: Metadata = {
  title: "Discovered Jobs",
  description: "Discover and evaluate relevant job opportunities.",
};

function JobsSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function JobsPageContent() {
  await connection();
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/login");
  }

  return (
    <div className="min-h-screen bg-muted/20">
      <WorkspaceHeader userEmail={user.email} activeTab="jobs" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">
              Discovered Jobs
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Up to 20 unique eligible jobs per run across Frontend, MERN &amp;
              React roles (India &amp; Remote).
            </p>
          </div>
          <Link
            href="/recommended"
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            View 70%+ Recommended
          </Link>
        </div>

        <JobsExplorer recommendedOnly={false} />
      </main>
    </div>
  );
}

export default function JobsPage() {
  return (
    <Suspense fallback={<JobsSkeleton />}>
      <JobsPageContent />
    </Suspense>
  );
}