import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 text-center">
      <p className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
        404 — Page Not Found
      </p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">
        We couldn&apos;t find that page
      </h1>
      <p className="mt-3 max-w-md text-sm text-muted-foreground">
        This page may still be under development or the URL might be incorrect.
      </p>
      <div className="mt-6">
        <Link href="/" className={buttonVariants({ variant: "default" })}>
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Back to Home
        </Link>
      </div>
    </div>
  );
}