import Link from "next/link";
import { Sparkles } from "lucide-react";
import { LogoutButton } from "@/components/auth/LogoutButton";
import { ThemeToggle } from "@/components/theme/ThemeToggle";

type ActiveTab =
  | "dashboard"
  | "resume"
  | "jobs"
  | "recommended"
  | "studio"
  | "approvals"
  | "applications"
  | "agent-activity"
  | "settings";

const navItems: { key: ActiveTab; label: string; href: string }[] = [
  { key: "dashboard", label: "Dashboard", href: "/dashboard" },
  { key: "resume", label: "Resume", href: "/resume" },
  { key: "jobs", label: "Jobs", href: "/jobs" },
  { key: "recommended", label: "Recommended", href: "/recommended" },
  { key: "studio", label: "Resume Studio", href: "/resume-studio" },
  { key: "approvals", label: "Approvals", href: "/approvals" },
  { key: "applications", label: "Applications", href: "/applications" },
  { key: "agent-activity", label: "Agent Activity", href: "/agent-activity" },
  { key: "settings", label: "Settings", href: "/settings" },
];

export function WorkspaceHeader({
  userEmail,
  activeTab,
}: {
  userEmail: string | null | undefined;
  activeTab: ActiveTab;
}) {
  return (
    <header className="border-b border-border bg-background">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex flex-wrap items-center gap-5">
          <Link href="/" className="flex items-center gap-2 font-semibold">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Sparkles className="h-4 w-4" />
            </span>
            <span>JobPilot AI</span>
          </Link>

          <nav className="flex flex-wrap items-center gap-3.5 text-sm">
            {navItems.map((item) => (
              <Link
                key={item.key}
                href={item.href}
                className={
                  activeTab === item.key
                    ? "font-semibold text-foreground"
                    : "text-muted-foreground transition-colors hover:text-foreground"
                }
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          {userEmail && (
            <span className="hidden text-sm text-muted-foreground xl:inline">
              {userEmail}
            </span>
          )}
          <ThemeToggle />
          <LogoutButton />
        </div>
      </div>
    </header>
  );
}