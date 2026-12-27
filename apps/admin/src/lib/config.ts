import "server-only";

/**
 * Server settings. Local development works with no environment at all: the fallbacks below match the
 * Docker Compose stack and the Keycloak realm file, and are refused in production.
 */
const production = process.env.NODE_ENV === "production";

function setting(name: string, localDefault: string): string {
  const value = process.env[name];
  if (value) return value;
  if (production) throw new Error(`${name} must be set in production.`);
  return localDefault;
}

/** Read on use, not on import, so `next build` works without the production environment. */
export const config = {
  /** The API gateway (Traefik). */
  get apiUrl() {
    return setting("BODYSCRIPT_API_URL", "http://localhost:8000");
  },
  /** Encrypts the session cookie. Generate one with `openssl rand -base64 32` for real deployments. */
  get authSecret() {
    return setting("AUTH_SECRET", "local-only-admin-session-secret-not-for-production");
  },
  get keycloakIssuer() {
    return setting("AUTH_KEYCLOAK_ISSUER", "http://localhost:8080/realms/bodyscript");
  },
  get keycloakClientId() {
    return setting("AUTH_KEYCLOAK_ID", "bodyscript-admin");
  },
  get keycloakClientSecret() {
    return setting("AUTH_KEYCLOAK_SECRET", "admin-portal-local");
  },
  /** Cookies are marked Secure (and get the __Secure- prefix) when the portal is served over https. */
  get secureCookies() {
    return (process.env.AUTH_URL ?? "").startsWith("https://");
  },
};
