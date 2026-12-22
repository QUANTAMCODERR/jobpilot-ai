"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bell,
  Bot,
  Check,
  Clock,
  RefreshCw,
  Sparkles,
  TriangleAlert,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import {
  fetchAgentTaskDetail,
  fetchAgentTasks,
  fetchDashboardSummary,
  fetchRecentAgentLogs,
  markNotificationRead,
  triggerAgentPipeline,
} from "@/services/agentsService";
import type {
  AgentExecutionLog,
  AgentTask,
  AgentTaskDetail,
  DashboardSummary,
} from "@/types/agents";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

async function getAccessToken(): Promise<string> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session?.access_token) {
    throw new Error("Session expired. Please sign in again.");
  }
  return session.access_token;
}

async function fetchInitialActivity() {
  const token = await getAccessToken();
  const [summary, tasks, logs] = await Promise.all([
    fetchDashboardSummary(token),
    fetchAgentTasks(token),
    fetchRecentAgentLogs(token),
  ]);
  const latestDetail = tasks[0]
    ? await fetchAgentTaskDetail(token, tasks[0].id)
    : null;
  return { summary, tasks, logs, latestDetail };
}

export function AgentActivityPanel() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [tasks, setTasks] = useState<AgentTask[]>([]);
  const [logs, setLogs] = useState<AgentExecutionLog[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<AgentTaskDetail | null>(
    null
  );
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [isPolling, setIsPolling] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [isTriggering, setIsTriggering] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    fetchInitialActivity()
      .then((res) => {
        if (!active) return;
        setSummary(res.summary);
        setTasks(res.tasks);
        setLogs(res.logs);
        setSelectedDetail(res.latestDetail);
        if (
          res.latestDetail &&
          (res.latestDetail.task.status === "queued" ||
            res.latestDetail.task.status === "running")
        ) {
          setActiveTaskId(res.latestDetail.task.id);
          setIsPolling(true);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load agent activity."
        );
      })
      .finally(() => {
        if (!active) return;
        setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!activeTaskId || !isPolling) return;
    let active = true;

    const interval = setInterval(() => {
      void getAccessToken()
        .then((token) =>
          Promise.all([
            fetchAgentTaskDetail(token, activeTaskId),
            fetchDashboardSummary(token),
            fetchAgentTasks(token),
            fetchRecentAgentLogs(token),
          ])
        )
        .then(([detail, freshSummary, freshTasks, freshLogs]) => {
          if (!active) return;
          setSelectedDetail(detail);
          setSummary(freshSummary);
          setTasks(freshTasks);
          setLogs(freshLogs);
          if (
            detail.task.status === "completed" ||
            detail.task.status === "failed" ||
            detail.task.status === "paused"
          ) {
            setIsPolling(false);
          }
        })
        .catch(() => {
          // Ignore transient poll hiccup
        });
    }, 2000);

    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [activeTaskId, isPolling]);

  async function handleRefresh() {
    setIsLoading(true);
    setError(null);
    try {
      const res = await fetchInitialActivity();
      setSummary(res.summary);
      setTasks(res.tasks);
      setLogs(res.logs);
      setSelectedDetail(res.latestDetail);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to refresh activity."
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleRunPipeline() {
    setIsTriggering(true);
    setError(null);
    try {
      const token = await getAccessToken();
      const created = await triggerAgentPipeline(token, false);
      setActiveTaskId(created.id);
      setIsPolling(true);
      setTasks((prev) => [created, ...prev]);
      setSelectedDetail({ task: created, logs: [] });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to trigger AI workflow."
      );
    } finally {
      setIsTriggering(false);
    }
  }

  async function handleSelectTask(taskId: string) {
    setError(null);
    try {
      const token = await getAccessToken();
      const detail = await fetchAgentTaskDetail(token, taskId);
      setSelectedDetail(detail);
      setActiveTaskId(taskId);
      setIsPolling(
        detail.task.status === "queued" || detail.task.status === "running"
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load task logs.");
    }
  }

  async function handleMarkRead(notificationId: string) {
    try {
      const token = await getAccessToken();
      await markNotificationRead(token, notificationId);
      setSummary((prev) =>
        prev
          ? {
              ...prev,
              unread_notifications_count: Math.max(
                0,
                prev.unread_notifications_count - 1
              ),
              notifications: prev.notifications.map((n) =>
                n.id === notificationId ? { ...n, is_read: true } : n
              ),
            }
          : prev
      );
    } catch {
      // Ignore non-critical read error
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-32 animate-pulse rounded-xl border border-border bg-muted/40" />
        <div className="h-64 animate-pulse rounded-xl border border-border bg-muted/40" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
        >
          <div className="flex items-start gap-2">
            <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => void handleRefresh()}>
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
            Retry
          </Button>
        </div>
      )}

      {/* Orchestrator Control Bar */}
      <Card>
        <CardContent className="flex flex-col justify-between gap-4 pt-6 sm:flex-row sm:items-center">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Bot className="h-5 w-5 text-foreground" />
              <h2 className="text-lg font-semibold">
                LangGraph 6-Agent Pipeline
              </h2>
              <Badge
                variant={summary?.automation_enabled ? "default" : "secondary"}
              >
                {summary?.automation_enabled
                  ? "Automation Active (9:00 AM IST)"
                  : "Automation Paused"}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground">
              Runs Resume Agent → Job Search Agent → Matching Agent → Resume
              Studio Agent → Application Agent (Approval Queue) → Tracking
              Agent asynchronously.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleRefresh()}
            >
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              Refresh
            </Button>
            <Button
              size="sm"
              disabled={isTriggering || isPolling}
              onClick={() => void handleRunPipeline()}
            >
              <Sparkles className="mr-1.5 h-4 w-4" />
              {isPolling
                ? "Pipeline Running..."
                : isTriggering
                  ? "Queueing..."
                  : "Run Autonomous Pipeline"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Live Metrics */}
      {summary && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Discovered Jobs", value: summary.discovered_jobs_count, href: "/jobs" },
            { label: "Recommended (70%+)", value: summary.recommended_jobs_count, href: "/recommended" },
            { label: "Pending Approvals", value: summary.pending_approvals_count, href: "/approvals" },
            { label: "Submitted / Interview", value: summary.submitted_count, href: "/applications" },
            { label: "Unverified", value: summary.unverified_count, href: "/applications" },
          ].map((stat) => (
            <Link key={stat.label} href={stat.href}>
              <Card className="transition-colors hover:bg-muted/40">
                <CardContent className="pt-4">
                  <p className="text-xs text-muted-foreground">{stat.label}</p>
                  <p className="mt-1 text-2xl font-bold">{stat.value}</p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Recent Runs */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="text-base">Recent Pipeline Tasks</CardTitle>
            <CardDescription>
              Select any run to inspect per-agent execution logs.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {tasks.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No agent runs yet. Click &ldquo;Run Autonomous Pipeline&rdquo;
                above to execute all 6 agents.
              </p>
            ) : (
              tasks.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => void handleSelectTask(t.id)}
                  className={`w-full rounded-lg border p-3 text-left text-xs transition-colors ${
                    selectedDetail?.task.id === t.id
                      ? "border-primary bg-muted/50"
                      : "border-border hover:bg-muted/30"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold capitalize">
                      {t.task_type.replaceAll("_", " ")}
                    </span>
                    <Badge
                      variant={
                        t.status === "completed"
                          ? "default"
                          : t.status === "failed"
                            ? "destructive"
                            : "secondary"
                      }
                      className="capitalize"
                    >
                      {t.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">
                    {t.current_agent ? `Last agent: ${t.current_agent}` : "Queued"} •{" "}
                    {new Date(t.created_at).toLocaleString()}
                  </p>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        {/* Selected Run Execution Trace */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-base">
              Agent Execution Trace
            </CardTitle>
            <CardDescription>
              Step-by-step visibility into what each AI agent did.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {selectedDetail ? (
              <>
                {Boolean(selectedDetail.task.result_summary?.summary_message) && (
                  <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs">
                    <span className="font-semibold">Summary: </span>
                    {String(selectedDetail.task.result_summary.summary_message)}
                  </div>
                )}

                {selectedDetail.logs.length === 0 ? (
                  <p className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Clock className="h-4 w-4" />
                    Waiting for worker logs...
                  </p>
                ) : (
                  <div className="space-y-2">
                    {selectedDetail.logs.map((log) => (
                      <div
                        key={log.id}
                        className="rounded-md border border-border p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold">
                            {log.agent_name}
                          </span>
                          <Badge variant="outline" className="capitalize">
                            {log.step_status}
                          </Badge>
                        </div>
                        <p className="mt-1 text-muted-foreground">
                          {log.message}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs text-muted-foreground">
                Select a task on the left or start a new run.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Notifications & Daily Digests */}
      {summary && summary.notifications.length > 0 && (
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-muted-foreground" />
              <CardTitle className="text-base">
                Daily Summaries &amp; Notifications (
                {summary.unread_notifications_count} unread)
              </CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {summary.notifications.map((n) => (
              <div
                key={n.id}
                className="flex flex-col justify-between gap-2 rounded-lg border border-border p-3 text-xs sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{n.title}</span>
                    {!n.is_read && <Badge>New</Badge>}
                  </div>
                  <p className="mt-0.5 text-muted-foreground">{n.message}</p>
                </div>
                {!n.is_read && (
                  <Button
                    variant="outline"
                    size="xs"
                    onClick={() => void handleMarkRead(n.id)}
                  >
                    <Check className="mr-1 h-3 w-3" />
                    Mark Read
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Recent Global Logs fallback */}
      {logs.length > 0 && (
        <div className="text-right text-xs text-muted-foreground">
          Showing {logs.length} recent execution events •{" "}
          <Link href="/approvals" className="underline underline-offset-4">
            Review Pending Approvals
          </Link>
        </div>
      )}
    </div>
  );
}