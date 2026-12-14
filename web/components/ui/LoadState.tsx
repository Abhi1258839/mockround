import { Button } from "@/components/ui/Button";
import type { ApiError } from "@/lib/api";

/** Loading and error placeholders for screens that read from the API. */
export function LoadState({ loading, error, onRetry }: { loading: boolean; error: ApiError | null; onRetry?: () => void }) {
  if (error) {
    return (
      <div role="alert" className="rounded-[var(--radius-card)] bg-error-soft p-5 text-sm text-error">
        <p>{error.message}</p>
        {onRetry && (
          <Button variant="secondary" className="mt-3" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    );
  }
  if (loading) return <p className="py-8 text-muted">Loading…</p>;
  return null;
}
