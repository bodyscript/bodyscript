/**
 * Typed client for the BodyScript API (decision D35). Types are generated from each service's OpenAPI spec:
 *   uv run python scripts/export_openapi.py && pnpm --filter @bodyscript/api-client generate
 * A backend change that breaks a client then fails `tsc` instead of failing at runtime.
 */
import createClient, { type Middleware } from "openapi-fetch";

import type { components as Catalog, paths as CatalogPaths } from "./generated/catalog";
import type { components as Notification, paths as NotificationPaths } from "./generated/notification";
import type { components as Profile, paths as ProfilePaths } from "./generated/profile";
import type { components as Progress, paths as ProgressPaths } from "./generated/progress";
import type { components as Scan, paths as ScanPaths } from "./generated/scan";

/** Every schema the API returns or accepts, by name: `Schemas["ScanOut"]`, `Schemas["Plan"]`, ... */
export type Schemas = Scan["schemas"] &
  Profile["schemas"] &
  Catalog["schemas"] &
  Progress["schemas"] &
  Notification["schemas"];

export type ScanStatus = Schemas["ScanStatus"];
export type Answers = Schemas["Answers"];
export type InBodyValues = Schemas["InBodyValues"];
export type Plan = Schemas["Plan"];

/** Statuses after which a scan no longer changes. */
export const FINISHED: readonly ScanStatus[] = ["completed", "failed"];

export interface ApiOptions {
  /** The gateway, e.g. http://localhost:8000 */
  baseUrl: string;
  /** The current access token, or null when signed out. Called before every request. */
  getToken: () => string | null | Promise<string | null>;
  /** Called on 401, e.g. to refresh the token or sign out. */
  onUnauthorized?: () => void;
  fetch?: typeof fetch;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
    /** Seconds to wait, from the Retry-After header of a 429 or 503. */
    readonly retryAfter?: number,
  ) {
    super(detail(body) ?? `Request failed (${status})`);
    this.name = "ApiError";
  }
}

/** Field names the server flagged, from a 422 that carries `detail.flags`. */
export function flaggedFields(error: unknown): string[] {
  if (!(error instanceof ApiError) || error.status !== 422) return [];
  const value = (error.body as { detail?: { flags?: unknown } } | undefined)?.detail?.flags;
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function detail(body: unknown): string | undefined {
  if (body && typeof body === "object" && "detail" in body) {
    const value = (body as { detail: unknown }).detail;
    if (typeof value === "string") return value;
    if (Array.isArray(value)) return value.map((item) => item?.msg ?? String(item)).join(" ");
    // our services send { message, ... } when they add details, such as the flagged fields
    if (value && typeof value === "object" && "message" in value && typeof value.message === "string") return value.message;
  }
  return undefined;
}

export function createApi(options: ApiOptions) {
  // Both hooks return nothing: openapi-fetch then keeps the original request and response. Returning them
  // fails on React Native, whose fetch Response is not the global Response class openapi-fetch checks against.
  const auth: Middleware = {
    async onRequest({ request }) {
      const token = await options.getToken();
      if (token) request.headers.set("Authorization", `Bearer ${token}`);
    },
    async onResponse({ response }) {
      if (response.status === 401) options.onUnauthorized?.();
    },
  };
  function client<Paths extends {}>() {
    const instance = createClient<Paths>({ baseUrl: options.baseUrl, fetch: options.fetch });
    instance.use(auth);
    return instance;
  }
  return {
    scan: client<ScanPaths>(),
    profile: client<ProfilePaths>(),
    catalog: client<CatalogPaths>(),
    progress: client<ProgressPaths>(),
    notification: client<NotificationPaths>(),
  };
}

export type Api = ReturnType<typeof createApi>;

/** Turns an openapi-fetch result into data or a thrown ApiError, which is what TanStack Query expects. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await call;
  if (!response.ok) throw new ApiError(response.status, error, Number(response.headers.get("Retry-After")) || undefined);
  return data as T;
}
