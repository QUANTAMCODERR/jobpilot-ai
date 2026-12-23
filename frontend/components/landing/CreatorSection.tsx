import Link from "next/link";
import { ExternalLink, Sparkles, User } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const skillGroups = [
  {
    label: "Frontend",
    items: ["React.js", "Next.js", "TypeScript", "JavaScript", "Tailwind CSS"],
  },
  {
    label: "Backend & Databases",
    items: ["Node.js", "Express.js", "Python", "FastAPI", "PostgreSQL", "MongoDB"],
  },
  {
    label: "AI & DevOps",
    items: ["LangGraph", "Generative AI", "REST APIs", "Docker", "Git & GitHub"],
  },
];

export function CreatorSection() {
  return (
    <section
      id="creator"
      className="border-t border-border/60 bg-muted/20 py-16 sm:py-20"
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <Card className="border-border bg-background shadow-sm">
          <CardContent className="grid gap-8 p-6 sm:p-10 lg:grid-cols-12 lg:items-center">
            {/* Left: Identity, Bio & Links */}
            <div className="space-y-5 lg:col-span-7">
              <Badge variant="outline" className="gap-1.5">
                <User className="h-3.5 w-3.5" />
                Built By Tushar Gujjanwar
              </Badge>

              <div className="space-y-2">
                <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
                  MCA Graduate &amp; Full-Stack / GenAI Developer
                </h2>
                <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                  Hi, I&apos;m <strong>Tushar Gujjanwar</strong>, a full-stack
                  software developer from India specializing in the MERN stack,
                  Next.js, FastAPI, PostgreSQL, and Generative AI workflows.
                  JobPilot AI demonstrates end-to-end system architecture,
                  multi-agent orchestration, and human-in-the-loop automation.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <a
                  href="https://tushargujjanwar.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cn(
                    buttonVariants({ variant: "default", size: "default" }),
                    "px-4"
                  )}
                >
                  Visit Portfolio
                  <ExternalLink className="ml-1.5 h-4 w-4" />
                </a>
                <a
                  href="https://github.com/QUANTAMCODERR"
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cn(
                    buttonVariants({ variant: "outline", size: "default" }),
                    "px-4"
                  )}
                >
                  GitHub (@QUANTAMCODERR)
                  <ExternalLink className="ml-1.5 h-4 w-4" />
                </a>
                <Link
                  href="https://github.com/QUANTAMCODERR/jobpilot-ai"
                  target="_blank"
                  rel="noopener noreferrer"
                  className={buttonVariants({ variant: "ghost", size: "default" })}
                >
                  <Sparkles className="mr-1.5 h-4 w-4" />
                  Project Repo
                </Link>
              </div>
            </div>

            {/* Right: Organized Tech Stack Box */}
            <div className="lg:col-span-5">
              <Card className="border-border/80 bg-muted/30">
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                    Core Technical Stack
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  {skillGroups.map((group) => (
                    <div key={group.label} className="space-y-1.5">
                      <p className="text-xs font-medium text-foreground">
                        {group.label}
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {group.items.map((skill) => (
                          <Badge key={skill} variant="secondary">
                            {skill}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}