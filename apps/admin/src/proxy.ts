/**
 * Runs before every portal request. Auth.js checks the session (refreshing the Keycloak token when it is
 * about to expire and writing the new cookie) and sends anyone without an admin session to /signin.
 */
export { auth as proxy } from "@/auth";

export const config = {
  // everything except Auth.js itself, the sign-in page and static files
  matcher: ["/((?!api/auth|signin|_next/static|_next/image|favicon.ico|icon.svg|logo.svg).*)"],
};
