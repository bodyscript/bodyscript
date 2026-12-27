import "server-only";

import { ApiError, createApi, type Api } from "@bodyscript/api-client";
import { getToken } from "next-auth/jwt";
import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { refreshTokens } from "@/auth";
import { config } from "@/lib/config";

/**
 * The data access layer: every call to the BodyScript API goes through here, on the server, with the
 * signed-in admin's Keycloak token read from the encrypted session cookie (D40).
 */
export async function serverApi(): Promise<Api> {
  let token = await getToken({
    req: { headers: await headers() },
    secret: config.authSecret,
    secureCookie: config.secureCookies,
  });
  if (!token?.accessToken || token.error) redirect("/signin");
  // The proxy refreshes tokens close to expiry, but this request still carries the cookie it arrived with.
  // After a long pause that token has expired, so get a fresh one for this render only.
  if (token.expiresAt && Date.now() / 1000 > token.expiresAt - 10) {
    token = await refreshTokens(token);
    if (token.error) redirect("/signin");
  }
  const accessToken = token.accessToken ?? null;
  return createApi({ baseUrl: config.apiUrl, getToken: () => accessToken, fetch: (request) => fetch(request, { cache: "no-store" }) });
}

/** Data from an openapi-fetch call, or a thrown ApiError the page's error boundary shows. */
export async function load<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const { data, error, response } = await call;
  if (response.status === 401) redirect("/signin");
  if (!response.ok) throw new ApiError(response.status, error);
  return data as T;
}

/** The result a Server Action hands back to its form: ok, or a message to show. */
export type ActionResult = { ok: true; message?: string } | { ok: false; message: string };

export async function attempt(call: Promise<{ error?: unknown; response: Response }>): Promise<ActionResult> {
  const { error, response } = await call;
  if (response.ok) return { ok: true };
  if (response.status === 401) redirect("/signin");
  return { ok: false, message: new ApiError(response.status, error).message };
}
