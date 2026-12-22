import { Suspense } from "react";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import { AgentActivityPanel } from "@/components/agents/AgentActivityPanel";

export const metadata: Metadata = {
  title: "Agent Activity",
  description:
    "Monitor the 6 LangGraph AI agents, execution logs, and daily summaries.",
};

function ActivitySkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function AgentActivityContent() {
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
      <WorkspaceHeader userEmail={user.email} activeTab="agent-activity" />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Agent Activity</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Trigger the 6-agent LangGraph workflow asynchronously and inspect
            live execution logs and daily summaries.
          </p>
        </div>

        <AgentActivityPanel />
      </main>
    </div>
  );
}

export default function AgentActivityPage() {
  return (
    <Suspense fallback={<ActivitySkeleton />}>
      <AgentActivityContent />
    </Suspense>
  );
}