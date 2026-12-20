import type { NextRequest } from "next/server";
import { updateSession } from "@/lib/supabase/session";

export async function proxy(request: NextRequest) {
  return await updateSession(request);
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/resume/:path*",
    "/jobs/:path*",
    "/recommended/:path*",
    "/resume-studio/:path*",
    "/applications/:path*",
    "/approvals/:path*",
    "/agent-activity/:path*",
    "/settings/:path*",
    "/login",
    "/signup",
  ],
};