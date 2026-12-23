import Link from "next/link";
import { ShieldCheck, Sparkles } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-border bg-muted/30">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="flex flex-col justify-between gap-8 md:flex-row md:items-center">
          <div className="space-y-2">
            <Link href="/" className="inline-flex items-center gap-2 font-semibold">
              <span className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
                <Sparkles className="h-3.5 w-3.5" />
              </span>
              <span>JobPilot AI</span>
            </Link>
            <p className="max-w-sm text-sm text-muted-foreground">
              Your personal autonomous job hunting assistant. Built by{" "}
              <a
                href="https://tushargujjanwar.com"
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-foreground underline underline-offset-4"
              >
                Tushar Gujjanwar
              </a>
              .
            </p>
          </div>

          <div className="flex flex-wrap gap-6 text-sm text-muted-foreground">
            <Link href="#features" className="hover:text-foreground">
              Features
            </Link>
            <Link href="#how-it-works" className="hover:text-foreground">
              How It Works
            </Link>
            <Link href="#agents" className="hover:text-foreground">
              AI Agents
            </Link>
            <Link href="#safety" className="hover:text-foreground">
              Safety
            </Link>
            <Link href="#creator" className="hover:text-foreground">
              Developer
            </Link>
            <a
              href="https://tushargujjanwar.com"
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-foreground"
            >
              Portfolio
            </a>
          </div>
        </div>

        <div className="mt-8 flex flex-col items-start justify-between gap-4 border-t border-border pt-6 text-xs text-muted-foreground sm:flex-row sm:items-center">
          <p className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-foreground" />
            Strict user approval before submission • Zero fabricated experience
          </p>
          <p>© 2026 JobPilot AI • Tushar Gujjanwar</p>
        </div>
      </div>
    </footer>
  );
}