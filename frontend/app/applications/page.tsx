import { Suspense } from "react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { ApplicationTracker } from "@/components/applications/ApplicationTracker";

export const metadata: Metadata = {
  title: "Application Tracker",
  description: "Track your job applications, interviews, and follow-up dates.",
};

function TrackerSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function ApplicationsContent() {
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
      <WorkspaceHeader userEmail={user.email} activeTab="applications" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Application Tracker
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Monitor submitted, unverified, interview, and rejected applications
            with follow-up reminders.
          </p>
        </div>

        <ApplicationTracker />
      </main>
    </div>
  );
}

export default function ApplicationsPage() {
  return (
    <Suspense fallback={<TrackerSkeleton />}>
      <ApplicationsContent />
    </Suspense>
  );
}