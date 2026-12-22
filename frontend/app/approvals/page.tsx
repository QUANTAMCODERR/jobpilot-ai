import { Suspense } from "react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { ApprovalsQueue } from "@/components/applications/ApprovalsQueue";

export const metadata: Metadata = {
  title: "Pending Approvals",
  description:
    "Review prepared job applications and explicitly approve before submission.",
};

function ApprovalsSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function ApprovalsContent() {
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
      <WorkspaceHeader userEmail={user.email} activeTab="approvals" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Application Approvals
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Review every prepared application, tailored resume, and cover
            letter. Submissions are blocked on the backend until you explicitly
            approve.
          </p>
        </div>

        <ApprovalsQueue />
      </main>
    </div>
  );
}

export default function ApprovalsPage() {
  return (
    <Suspense fallback={<ApprovalsSkeleton />}>
      <ApprovalsContent />
    </Suspense>
  );
}