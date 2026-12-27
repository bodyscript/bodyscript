/**
 * Admin sign-in through Keycloak (D14) with Auth.js (D22), as a backend-for-frontend (D40):
 * the Keycloak tokens live only in Auth.js's encrypted, httpOnly cookie and are read on the server.
 * The session the browser can see holds the admin's name and email, never a token.
 */
import NextAuth from "next-auth";
import type { JWT } from "next-auth/jwt";
import Keycloak from "next-auth/providers/keycloak";

import { config } from "@/lib/config";

declare module "next-auth" {
  interface Session {
    error?: "RefreshFailed";
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    accessToken?: string;
    refreshToken?: string;
    /** Access token expiry, seconds since the epoch. */
    expiresAt?: number;
    roles?: string[];
    error?: "RefreshFailed";
  }
}

/** Realm roles from a Keycloak access token. The token was just issued to us, so it is not verified again here. */
export function realmRoles(accessToken: string | undefined): string[] {
  const payload = accessToken?.split(".")[1];
  if (!payload) return [];
  try {
    const claims = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    return claims?.realm_access?.roles ?? [];
  } catch {
    return [];
  }
}

const tokenUrl = () => `${config.keycloakIssuer}/protocol/openid-connect/token`;

/** Swaps the refresh token for a new access token. Keycloak keeps the old refresh token valid, so two calls are safe. */
export async function refreshTokens(token: JWT): Promise<JWT> {
  if (!token.refreshToken) return { ...token, error: "RefreshFailed" };
  const response = await fetch(tokenUrl(), {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "refresh_token",
      client_id: config.keycloakClientId,
      client_secret: config.keycloakClientSecret,
      refresh_token: token.refreshToken,
    }),
    cache: "no-store",
  });
  if (!response.ok) return { ...token, error: "RefreshFailed" };
  const body = (await response.json()) as { access_token: string; refresh_token?: string; expires_in: number };
  const roles = realmRoles(body.access_token);
  if (!roles.includes("admin")) return { ...token, error: "RefreshFailed" }; // admin role taken away since sign-in
  return {
    ...token,
    accessToken: body.access_token,
    refreshToken: body.refresh_token ?? token.refreshToken,
    expiresAt: Math.floor(Date.now() / 1000) + body.expires_in,
    roles,
    error: undefined,
  };
}

/** Ends the Keycloak session too, server to server, so signing out here also signs out of Keycloak. */
export async function endKeycloakSession(refreshToken: string | undefined): Promise<void> {
  if (!refreshToken) return;
  await fetch(`${config.keycloakIssuer}/protocol/openid-connect/logout`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: config.keycloakClientId,
      client_secret: config.keycloakClientSecret,
      refresh_token: refreshToken,
    }),
    cache: "no-store",
  })
    .then(async (response) => {
      if (!response.ok) console.warn(`Keycloak sign-out failed (${response.status}): ${await response.text()}`);
    })
    .catch(() => undefined); // signing out of the portal must not fail because Keycloak is down
}

// Built per request (lazy), so settings are read at runtime rather than during `next build`.
export const { handlers, auth, signIn, signOut } = NextAuth(() => ({
  secret: config.authSecret,
  trustHost: true,
  useSecureCookies: config.secureCookies,
  providers: [
    Keycloak({
      clientId: config.keycloakClientId,
      clientSecret: config.keycloakClientSecret,
      issuer: config.keycloakIssuer,
    }),
  ],
  pages: { signIn: "/signin", error: "/signin" },
  session: { strategy: "jwt", maxAge: 8 * 60 * 60 }, // a working day; Keycloak's own session can be longer
  callbacks: {
    // only admins get a portal session at all (D2)
    async signIn({ account }) {
      if (realmRoles(account?.access_token).includes("admin")) return true;
      // End the Keycloak session too, or the next sign-in would be stuck on the same non-admin account.
      if (account?.refresh_token) await endKeycloakSession(account.refresh_token);
      return "/signin?error=not-admin";
    },
    async jwt({ token, account }) {
      if (account) {
        return {
          ...token,
          // Auth.js gives each sign-in a random user id; the Keycloak id is what the services know people by
          sub: account.providerAccountId,
          accessToken: account.access_token,
          refreshToken: account.refresh_token,
          expiresAt: account.expires_at,
          roles: realmRoles(account.access_token),
        };
      }
      // refresh a little early, so the page rendered with this request still has a valid token
      if (token.expiresAt && Date.now() / 1000 < token.expiresAt - 120) return token;
      return refreshTokens(token);
    },
    session({ session, token }) {
      // copy only what the screen needs; tokens stay in the encrypted cookie
      session.user.id = token.sub ?? "";
      if (token.error) session.error = token.error;
      return session;
    },
    authorized({ auth }) {
      return Boolean(auth?.user) && !auth?.error;
    },
  },
}));
