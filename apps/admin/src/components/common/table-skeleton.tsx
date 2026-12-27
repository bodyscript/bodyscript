import { Skeleton } from "@/components/ui/skeleton";

/** Stands in for a table while its rows load. */
export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div aria-busy="true" aria-label="Loading" className="mt-5 overflow-hidden rounded-2xl border border-border bg-card">
      <div className="h-11 bg-secondary/60" />
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="flex items-center gap-6 border-t border-border px-5 py-4">
          <Skeleton className="h-4 w-1/4 bg-secondary" />
          <Skeleton className="h-4 w-1/6 bg-secondary" />
          <Skeleton className="h-4 w-1/6 bg-secondary" />
          <Skeleton className="ml-auto h-4 w-16 bg-secondary" />
        </div>
      ))}
    </div>
  );
}
