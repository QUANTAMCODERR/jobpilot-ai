export default function Loading() {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading page content"
      className="flex min-h-screen flex-col items-center justify-center gap-4 px-4"
    >
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-muted border-t-primary" />
      <p className="text-sm font-medium text-muted-foreground">
        Loading JobPilot AI...
      </p>
    </div>
  );
}