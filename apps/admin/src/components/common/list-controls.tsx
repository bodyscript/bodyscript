import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

type Params = Record<string, string | undefined>;

/** Builds a link to the same list with some parameters changed; empty values are dropped. */
export function listHref(path: string, params: Params, changes: Params = {}): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries({ ...params, ...changes })) if (value) query.set(key, value);
  const text = query.toString();
  return text ? `${path}?${text}` : path;
}

/** A plain GET form, so searching works without JavaScript and the URL can be shared. */
export function SearchForm({
  path,
  params,
  placeholder,
  label,
  children,
}: {
  path: string;
  params: Params;
  placeholder: string;
  label: string;
  children?: ReactNode;
}) {
  return (
    <form action={path} className="flex flex-wrap items-center gap-3" role="search">
      <label className="relative min-w-64 flex-1 sm:max-w-sm">
        <span className="sr-only">{label}</span>
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <input
          type="search"
          name="q"
          defaultValue={params.q ?? ""}
          placeholder={placeholder}
          className="h-10 w-full rounded-lg border border-input bg-card pr-3 pl-9 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30"
        />
      </label>
      {children}
      <button
        type="submit"
        className="h-10 rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground outline-none hover:bg-primary/85 focus-visible:ring-3 focus-visible:ring-ring/40"
      >
        Search
      </button>
    </form>
  );
}

/** "21–40 of 504" with previous and next links. */
export function Pager({
  path,
  params,
  page,
  pageSize,
  total,
}: {
  path: string;
  params: Params;
  page: number;
  pageSize: number;
  total: number;
}) {
  if (total === 0) return null;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const first = (page - 1) * pageSize + 1;
  const last = Math.min(total, page * pageSize);
  const link = (target: number, label: string, icon: ReactNode, disabled: boolean) =>
    disabled ? (
      <span className="flex h-9 items-center gap-1 rounded-lg px-3 text-sm text-muted-foreground/60" aria-disabled>
        {icon}
        {label}
      </span>
    ) : (
      <Link
        href={listHref(path, params, { page: target > 1 ? String(target) : undefined })}
        className="flex h-9 items-center gap-1 rounded-lg px-3 text-sm font-medium text-forest outline-none hover:bg-secondary focus-visible:ring-2 focus-visible:ring-ring"
      >
        {icon}
        {label}
      </Link>
    );
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center justify-between gap-4">
      <p className="tabular text-sm text-muted-foreground">
        {formatNumber(first)}–{formatNumber(last)} of {formatNumber(total)}
      </p>
      <div className="flex items-center gap-1">
        {link(page - 1, "Previous", <ChevronLeft className="size-4" aria-hidden />, page <= 1)}
        {link(page + 1, "Next", <ChevronRight className={cn("size-4 order-last")} aria-hidden />, page >= pages)}
      </div>
    </nav>
  );
}

/** Reads a single string from Next's searchParams, ignoring repeated keys. */
export function one(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value || undefined;
}

export function pageNumber(value: string | string[] | undefined): number {
  const page = Number(one(value));
  return Number.isInteger(page) && page > 0 ? page : 1;
}

export function EmptyRow({ columns, children }: { columns: number; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={columns} className="px-4 py-12 text-center text-sm text-muted-foreground">
        {children}
      </td>
    </tr>
  );
}
