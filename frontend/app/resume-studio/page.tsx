import { Suspense } from "react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { ResumeStudioWorkspace } from "@/components/studio/ResumeStudioWorkspace";

export const metadata: Metadata = {
  title: "Resume Studio",
  description:
    "Tailor ATS-friendly resumes and personalized cover letters for specific jobs.",
};

function StudioSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-36 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function ResumeStudioContent({
  searchParams,
}: {
  searchParams: Promise<{ jobId?: string }>;
}) {
  await connection();
  const { jobId } = await searchParams;

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/login");
  }

  return (
    <div className="min-h-screen bg-muted/20">
      <WorkspaceHeader userEmail={user.email} activeTab="studio" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Resume Studio</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Customize your resume and cover letter per job description while
            preserving 100% factual accuracy.
          </p>
        </div>

        <ResumeStudioWorkspace initialJobId={jobId} />
      </main>
    </div>
  );
}

export default function ResumeStudioPage({
  searchParams,
}: {
  searchParams: Promise<{ jobId?: string }>;
}) {
  return (
    <Suspense fallback={<StudioSkeleton />}>
      <ResumeStudioContent searchParams={searchParams} />
    </Suspense>
  );
}