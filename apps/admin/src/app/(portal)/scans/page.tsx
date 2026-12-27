import type { Schemas, ScanStatus } from "@bodyscript/api-client";
import { X } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyRow, Pager, listHref, one, pageNumber } from "@/components/common/list-controls";
import { PageHeader } from "@/components/common/page-header";
import { STATUSES, STATUS_LABEL, ScanStatusBadge } from "@/components/common/scan-status";
import { TableSkeleton } from "@/components/common/table-skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { load, serverApi } from "@/lib/api";
import { formatDateTime, formatDuration, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Scans" };

const PAGE_SIZE = 50;
const UUID = /^[0-9a-f-]{36}$/i;

/** How the sheet was read: the text layer of a PDF, or the pictures of a photo or scanned PDF. */
const READ_FROM: Record<string, string> = { pdf: "PDF text", scanned_pdf: "Scanned PDF", photo: "Photo", manual: "Entered by hand" };

/** The scan's own field names, as the person sees them on the sheet. */
const FIELD: Record<string, string> = {
  weight_kg: "weight",
  height_cm: "height",
  age: "age",
  gender: "sex",
  smm_kg: "muscle mass",
  bfm_kg: "fat mass",
  ffm_kg: "fat-free mass",
  pbf_percent: "body fat %",
  bmr_kcal: "BMR",
};

export default function ScansPage({ searchParams }: PageProps<"/scans">) {
  return (
    <>
      <PageHeader
        title="Scans"
        description="Every uploaded sheet and where it is now. Body values stay with the person: this list only shows how each scan moved."
      />
      <Suspense fallback={<TableSkeleton rows={8} />}>
        <ScansList searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function ScansList({ searchParams }: { searchParams: PageProps<"/scans">["searchParams"] }) {
  const query = await searchParams;
  const status = STATUSES.find((value) => value === one(query.status));
  const user = one(query.user);
  const userId = user && UUID.test(user) ? user : undefined;
  const params = { status, user: userId };
  const page = pageNumber(query.page);

  const api = await serverApi();
  const [scans, stats] = await Promise.all([
    load(
      api.scan.GET("/v1/admin/scans", {
        params: { query: { status, user_id: userId, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
      }),
    ),
    // Counts per status only make sense across everyone, so they are left out when one person is picked.
    userId ? null : load(api.scan.GET("/v1/admin/scans/stats")),
  ]);

  return (
    <>
      <StatusFilter current={status} user={userId} stats={stats} />
      {userId ? (
        <p className="mt-4 flex flex-wrap items-center gap-2 rounded-xl bg-secondary px-4 py-2.5 text-sm text-forest">
          Showing scans from one person
          <span className="tabular font-mono text-[13px] text-muted-foreground">{userId.slice(0, 8)}</span>
          <Link
            href={listHref("/scans", { status })}
            className="ml-auto inline-flex items-center gap-1 rounded-md font-medium outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="size-3.5" aria-hidden />
            Show everyone
          </Link>
        </p>
      ) : null}

      <div className="mt-5 overflow-hidden rounded-2xl border border-border bg-card">
        <Table>
          <TableHeader className="bg-secondary/60">
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-48 pl-5">Uploaded</TableHead>
              <TableHead className="w-48">Status</TableHead>
              <TableHead className="w-28">Person</TableHead>
              <TableHead className="pr-5">What happened</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {scans.items.length === 0 ? (
              <EmptyRow columns={4}>
                {status ? `No scans are “${STATUS_LABEL[status].toLowerCase()}” right now.` : "No one has uploaded a scan yet."}
              </EmptyRow>
            ) : (
              scans.items.map((scan) => <ScanRow key={scan.id} scan={scan} params={params} />)
            )}
          </TableBody>
        </Table>
      </div>
      <Pager path="/scans" params={params} page={page} pageSize={PAGE_SIZE} total={scans.total} />
    </>
  );
}

function StatusFilter({
  current,
  user,
  stats,
}: {
  current: ScanStatus | undefined;
  user: string | undefined;
  stats: Schemas["ScanStats"] | null;
}) {
  const chip = (status: ScanStatus | undefined, label: string, count: number | undefined) => {
    const active = status === current;
    return (
      <li key={status ?? "all"}>
        <Link
          href={listHref("/scans", { status, user })}
          aria-current={active ? "page" : undefined}
          className={cn(
            "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium whitespace-nowrap outline-none focus-visible:ring-2 focus-visible:ring-ring",
            active ? "border-forest bg-forest text-white" : "border-border bg-card text-forest hover:border-primary/50",
          )}
        >
          {label}
          {count !== undefined ? (
            <span className={cn("tabular", active ? "text-lime" : "text-muted-foreground")}>{formatNumber(count)}</span>
          ) : null}
        </Link>
      </li>
    );
  };
  return (
    <nav aria-label="Filter by status">
      <ul className="flex flex-wrap gap-2">
        {chip(undefined, "All", stats?.total)}
        {STATUSES.map((status) => chip(status, STATUS_LABEL[status], stats ? (stats.by_status[status] ?? 0) : undefined))}
      </ul>
    </nav>
  );
}

function ScanRow({ scan, params }: { scan: Schemas["AdminScan"]; params: { status?: string; user?: string } }) {
  const finished = scan.status === "completed" || scan.status === "failed" || scan.status === "expired";
  const took = scan.completed_at
    ? formatDuration(scan.created_at, scan.completed_at)
    : finished
      ? formatDuration(scan.created_at, scan.updated_at)
      : `${formatDuration(scan.created_at)} so far`;
  return (
    <TableRow>
      <TableCell className="py-3 pl-5 align-top whitespace-nowrap">
        <p className="tabular text-forest">{formatDateTime(scan.created_at)}</p>
        <p className="text-[13px] text-muted-foreground">
          {scan.source ? (READ_FROM[scan.source] ?? scan.source) : scan.file_type === "pdf" ? "PDF" : "Photo"}
        </p>
      </TableCell>
      <TableCell className="py-3 align-top">
        <ScanStatusBadge status={scan.status} />
        <p className="tabular mt-1 text-[13px] whitespace-nowrap text-muted-foreground">{took}</p>
      </TableCell>
      <TableCell className="py-3 align-top">
        {params.user ? (
          <span className="font-mono text-[13px] text-muted-foreground">{scan.user_id.slice(0, 8)}</span>
        ) : (
          <Link
            href={listHref("/scans", { ...params, user: scan.user_id, page: undefined })}
            title="Show only this person's scans"
            className="rounded font-mono text-[13px] text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
          >
            {scan.user_id.slice(0, 8)}
          </Link>
        )}
      </TableCell>
      <TableCell className="py-3 pr-5 align-top text-[13px] whitespace-normal text-muted-foreground">
        <Outcome scan={scan} />
      </TableCell>
    </TableRow>
  );
}

function Outcome({ scan }: { scan: Schemas["AdminScan"] }) {
  if (scan.error) return <span className="text-destructive">{scan.error}</span>;
  if (scan.plan_error) return <span className="text-warning">Targets sent, but no plan: {scan.plan_error}</span>;
  if (scan.flagged_fields.length > 0) {
    const fields = scan.flagged_fields.map((field) => FIELD[field] ?? field.replaceAll("_", " "));
    const verb = scan.status === "needs_confirmation" ? "Asked them to check" : "They checked";
    return (
      <>
        {verb} {fields.slice(0, 3).join(", ")}
        {fields.length > 3 ? ` and ${fields.length - 3} more` : ""}
      </>
    );
  }
  return scan.status === "completed" ? <>Read cleanly</> : <>–</>;
}
