"use client";

import { Button } from "@/components/ui/button";

export default function PortalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  // in production Next.js replaces server error messages with a digest, so show ours only in development
  const detail = process.env.NODE_ENV === "development" ? error.message : null;
  return (
    <div role="alert" className="max-w-xl rounded-2xl border border-border bg-card p-8">
      <h1 className="text-xl font-semibold text-forest">This page couldn&apos;t load</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        One of the BodyScript services didn&apos;t answer. Check that the backend is running, then try again.
      </p>
      {detail ? <p className="mt-4 rounded-lg bg-secondary px-3 py-2 font-mono text-xs text-forest">{detail}</p> : null}
      {error.digest ? <p className="mt-4 text-xs text-muted-foreground">Reference: {error.digest}</p> : null}
      <Button className="mt-6" onClick={reset}>
        Try again
      </Button>
    </div>
  );
}
