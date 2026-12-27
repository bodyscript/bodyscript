"use server";

import { getToken } from "next-auth/jwt";
import { headers } from "next/headers";

import { endKeycloakSession, signOut } from "@/auth";
import { config } from "@/lib/config";

export async function signOutEverywhere() {
  const token = await getToken({
    req: { headers: await headers() },
    secret: config.authSecret,
    secureCookie: config.secureCookies,
  });
  await endKeycloakSession(token?.refreshToken);
  await signOut({ redirectTo: "/signin" });
}
