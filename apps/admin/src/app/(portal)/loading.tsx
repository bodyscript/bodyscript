import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div aria-busy="true" aria-label="Loading" className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-56 bg-secondary" />
        <Skeleton className="h-4 w-96 max-w-full bg-secondary" />
      </div>
      <Skeleton className="h-40 w-full rounded-2xl bg-secondary" />
      <Skeleton className="h-72 w-full rounded-2xl bg-secondary" />
    </div>
  );
}
