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
  title: "Recommended Jobs",
  description: "Jobs scoring 70% or higher against your career profile.",
};

function RecommendedSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function RecommendedPageContent() {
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
      <WorkspaceHeader userEmail={user.email} activeTab="recommended" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">
              Recommended Jobs (70%+ Match)
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              High-relevance roles filtered by your weighted match score.
            </p>
          </div>
          <Link
            href="/jobs"
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            View All Discovered
          </Link>
        </div>

        <JobsExplorer recommendedOnly={true} />
      </main>
    </div>
  );
}

export default function RecommendedPage() {
  return (
    <Suspense fallback={<RecommendedSkeleton />}>
      <RecommendedPageContent />
    </Suspense>
  );
}