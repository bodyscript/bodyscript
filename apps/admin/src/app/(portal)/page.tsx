import type { Schemas, ScanStatus } from "@bodyscript/api-client";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense, type ReactNode } from "react";

import { PageHeader } from "@/components/common/page-header";
import { STATUS_LABEL } from "@/components/common/scan-status";
import { UploadsChart } from "@/components/dashboard/uploads-chart";
import { Skeleton } from "@/components/ui/skeleton";
import { load, serverApi } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Overview" };

/** The path a scan takes, in order; failed and expired are where it can leave the path. */
const FLOW: ScanStatus[] = [
  "uploaded",
  "preprocessing",
  "extracting",
  "needs_confirmation",
  "calculating",
  "planning",
  "completed",
];
const EXITS: ScanStatus[] = ["failed", "expired"];

const GOALS: Record<string, string> = { lose_fat: "Lose fat", maintain: "Stay as they are", gain_muscle: "Build muscle" };

/** Each service answers on its own; one being down leaves a gap, not a broken page. */
async function settle<T>(promise: Promise<T>): Promise<T | null> {
  try {
    return await promise;
  } catch {
    return null;
  }
}

export default function OverviewPage() {
  return (
    <>
      <PageHeader title="Overview" description="Where scans are in the pipeline, and how many people are using BodyScript." />
      <Suspense
        fallback={
          <div aria-busy="true" aria-label="Loading" className="flex flex-col gap-6">
            <Skeleton className="h-52 w-full rounded-2xl bg-forest/90" />
            <Skeleton className="h-80 w-full rounded-2xl bg-secondary" />
          </div>
        }
      >
        <Figures />
      </Suspense>
    </>
  );
}

async function Figures() {
  const api = await serverApi();
  const [scans, profiles, accounts, catalog, progress, notifications] = await Promise.all([
    settle(load(api.scan.GET("/v1/admin/scans/stats"))),
    settle(load(api.profile.GET("/v1/admin/profiles/stats"))),
    settle(load(api.profile.GET("/v1/admin/users", { params: { query: { limit: 1 } } }))),
    settle(load(api.catalog.GET("/v1/admin/catalog/stats"))),
    settle(load(api.progress.GET("/v1/admin/progress/stats"))),
    settle(load(api.notification.GET("/v1/admin/notifications/stats"))),
  ]);

  return (
    <>
      {scans ? <Pipeline stats={scans} /> : <Missing what="Scan figures" />}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section className="rounded-2xl border border-border bg-card p-6" aria-labelledby="uploads-title">
          <div className="mb-4 flex items-baseline justify-between gap-4">
            <h2 id="uploads-title" className="text-base font-semibold text-forest">
              Uploads, last 30 days
            </h2>
            {scans ? (
              <p className="tabular text-sm text-muted-foreground">{formatNumber(scans.last_7_days)} in the last 7 days</p>
            ) : null}
          </div>
          {scans?.daily ? <UploadsChart daily={scans.daily} /> : <Missing what="Upload history" />}
        </section>

        <section className="rounded-2xl border border-border bg-card p-6" aria-labelledby="people-title">
          <h2 id="people-title" className="mb-4 text-base font-semibold text-forest">
            People
          </h2>
          <dl className="divide-y divide-border">
            <Figure label="Accounts" value={accounts?.total} href="/users" />
            <Figure label="Finished onboarding" value={profiles?.onboarded} />
            <Figure label="Tracking progress (2+ scans)" value={progress?.users_with_progress} />
          </dl>
          {profiles && profiles.onboarded > 0 ? <Goals byGoal={profiles.by_goal} onboarded={profiles.onboarded} /> : null}
        </section>
      </div>

      <section className="mt-6 grid gap-6 rounded-2xl border border-border bg-card p-6 sm:grid-cols-2" aria-label="Content and messages">
        <div>
          <h2 className="mb-2 text-base font-semibold text-forest">Exercise catalog</h2>
          <dl className="divide-y divide-border">
            <Figure label="Enabled for plans" value={catalog?.enabled} href="/exercises" />
            <Figure label="Turned off" value={catalog ? catalog.total - catalog.enabled : undefined} />
          </dl>
        </div>
        <div>
          <h2 className="mb-2 text-base font-semibold text-forest">Notifications</h2>
          <dl className="divide-y divide-border">
            <Figure label="Sent in the last 7 days" value={notifications?.sent_last_7_days} />
            <Figure label="Phones registered for push" value={notifications?.devices} />
          </dl>
        </div>
      </section>
    </>
  );
}

function Pipeline({ stats }: { stats: Schemas["ScanStats"] }) {
  const count = (status: ScanStatus) => stats.by_status[status] ?? 0;
  return (
    <section aria-labelledby="pipeline-title" className="rounded-2xl bg-forest p-6 text-secondary sm:p-8">
      <div className="mb-8 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="pipeline-title" className="text-base font-semibold text-white">
          Scan pipeline
        </h2>
        <p className="tabular text-sm text-secondary/70">{formatNumber(stats.total)} scans in total</p>
      </div>
      <ol aria-label="Steps a scan goes through" className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-4 lg:grid-cols-7">
        {FLOW.map((status, index) => (
          <Stage key={status} status={status} value={count(status)} last={index === FLOW.length - 1} />
        ))}
      </ol>
      {/* Same columns as the steps above, so Failed and Expired sit under the first steps. */}
      <div className="mt-8 grid grid-cols-2 items-center gap-x-4 gap-y-4 border-t border-secondary/15 pt-6 sm:grid-cols-4 lg:grid-cols-7">
        <p className="col-span-2 text-[13px] text-secondary/60 sm:col-span-1">Stopped before a plan</p>
        <ul className="contents">
          {EXITS.map((status) => (
            <Stage key={status} status={status} value={count(status)} exit />
          ))}
        </ul>
      </div>
    </section>
  );
}

function Stage({ status, value, last, exit }: { status: ScanStatus; value: number; last?: boolean; exit?: boolean }) {
  const waiting = status === "needs_confirmation" && value > 0;
  const failed = status === "failed" && value > 0;
  return (
    <li>
      {/* Wide screens: a dot per step on one track, so every connector has the same length. */}
      {!exit ? (
        <div aria-hidden className="mb-4 hidden items-center lg:flex">
          <span
            className={cn(
              "size-2 shrink-0 rounded-full",
              value === 0 ? "bg-secondary/25" : "bg-white",
              waiting && "bg-lime ring-4 ring-lime/20",
            )}
          />
          {!last ? <span className="-mr-4 ml-2 h-px flex-1 bg-secondary/20" /> : null}
        </div>
      ) : null}
      <Link
        href={`/scans?status=${status}`}
        className="group -m-1 inline-flex flex-col rounded-lg p-1 outline-none focus-visible:ring-2 focus-visible:ring-lime"
      >
        <span
          className={cn(
            "tabular text-[2rem] leading-none font-semibold",
            value === 0 ? "text-secondary/35" : "text-white",
            waiting && "text-lime",
            failed && "text-[#F0A08C]",
          )}
        >
          {formatNumber(value)}
        </span>
        <span className="mt-2 text-[13px] leading-snug text-secondary/75 group-hover:text-white group-hover:underline">
          {STATUS_LABEL[status]}
        </span>
      </Link>
    </li>
  );
}

function Figure({ label, value, href }: { label: string; value: number | undefined; href?: string }) {
  const shown = value === undefined ? "–" : formatNumber(value);
  return (
    <div className="flex items-baseline justify-between gap-4 py-3">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="tabular text-lg font-semibold text-forest">
        {href && value !== undefined ? (
          <Link href={href} className="rounded outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring">
            {shown}
          </Link>
        ) : (
          shown
        )}
      </dd>
    </div>
  );
}

function Goals({ byGoal, onboarded }: { byGoal: Record<string, number>; onboarded: number }) {
  return (
    <div className="mt-5">
      <h3 className="mb-3 text-sm font-medium text-forest">What they&apos;re aiming for</h3>
      <ul className="flex flex-col gap-3">
        {Object.entries(GOALS).map(([goal, label]) => {
          const value = byGoal[goal] ?? 0;
          const share = Math.round((value / onboarded) * 100);
          return (
            <li key={goal}>
              <div className="mb-1 flex justify-between text-sm">
                <span className="text-foreground">{label}</span>
                <span className="tabular text-muted-foreground">
                  {formatNumber(value)} · {share}%
                </span>
              </div>
              <div className="h-1.5 rounded-full bg-secondary">
                <div className="h-1.5 rounded-full bg-primary" style={{ width: `${share}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Missing({ what }: { what: string }): ReactNode {
  return (
    <p className="rounded-2xl border border-dashed border-border p-6 text-sm text-muted-foreground">
      {what} aren&apos;t available right now: that service didn&apos;t answer.
    </p>
  );
}
