import { Suspense } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { ArrowLeft, Sparkles } from "lucide-react";
import { createClient } from "@/lib/supabase/server";
import { LogoutButton } from "@/components/auth/LogoutButton";
import { ResumeManager } from "@/components/resume/ResumeManager";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";

export const metadata: Metadata = {
  title: "Resume & Career Profile",
  description: "Upload PDF/DOCX resumes and review your extracted career profile.",
};

function ResumePageSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-10 w-64 animate-pulse rounded-md bg-muted" />
      <div className="h-44 animate-pulse rounded-xl border border-border bg-muted/40" />
      <div className="h-72 animate-pulse rounded-xl border border-border bg-muted/40" />
    </div>
  );
}

async function ResumePageContent() {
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
      <header className="border-b border-border bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 font-semibold">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Sparkles className="h-4 w-4" />
              </span>
              <span>JobPilot AI</span>
            </Link>

            <nav className="hidden items-center gap-4 text-sm sm:flex">
              <Link
                href="/dashboard"
                className="text-muted-foreground transition-colors hover:text-foreground"
              >
                Dashboard
              </Link>
              <Link href="/resume" className="font-medium text-foreground">
                Resume
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-muted-foreground sm:inline">
              {user.email}
            </span>
            <LogoutButton />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="mb-2 flex items-center gap-2">
              <Link
                href="/dashboard"
                className={buttonVariants({ variant: "ghost", size: "xs" })}
              >
                <ArrowLeft className="mr-1 h-3.5 w-3.5" />
                Dashboard
              </Link>
              <Badge variant="secondary">Module 7</Badge>
            </div>
            <h1 className="text-3xl font-bold tracking-tight">
              Resume &amp; Career Profile
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Upload your PDF or DOCX resume, verify extracted details, and keep
              your career profile accurate.
            </p>
          </div>
        </div>

        <ResumeManager />
      </main>
    </div>
  );
}

export default function ResumePage() {
  return (
    <Suspense fallback={<ResumePageSkeleton />}>
      <ResumePageContent />
    </Suspense>
  );
}