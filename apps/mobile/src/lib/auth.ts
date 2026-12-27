/**
 * Sign-in with Keycloak (D14): Authorization Code with PKCE in the system browser, tokens kept on the device.
 * Only the refresh token is stored (in the Keychain / Keystore); the access token lives in memory.
 */
import * as AuthSession from "expo-auth-session";
import * as SecureStore from "expo-secure-store";
import * as WebBrowser from "expo-web-browser";
import { create } from "zustand";

import { config } from "./config";

WebBrowser.maybeCompleteAuthSession();

const REFRESH_KEY = "bodyscript.refresh-token";
export const redirectUri = AuthSession.makeRedirectUri({ scheme: "bodyscript", path: "auth" });
export const scopes = ["openid", "profile", "email", "offline_access"];

let discovery: Promise<AuthSession.DiscoveryDocument> | null = null;
export function getDiscovery() {
  discovery ??= AuthSession.fetchDiscoveryAsync(config.authIssuer).catch((error) => {
    discovery = null; // try again next time
    throw error;
  });
  return discovery;
}

export type User = { id: string; email?: string; name?: string };

type Session = { accessToken: string; refreshToken?: string; expiresAt: number; idToken?: string };

type AuthState = {
  ready: boolean;
  session: Session | null;
  user: User | null;
  restore: () => Promise<void>;
  signedIn: (tokens: AuthSession.TokenResponse) => Promise<void>;
  signOut: () => Promise<void>;
};

function decode(token?: string): Record<string, unknown> {
  try {
    const part = token?.split(".")[1];
    if (!part) return {};
    const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(decodeURIComponent(escape(json)));
  } catch {
    return {};
  }
}

function toSession(tokens: AuthSession.TokenResponse): Session {
  return {
    accessToken: tokens.accessToken,
    refreshToken: tokens.refreshToken,
    idToken: tokens.idToken,
    expiresAt: (tokens.issuedAt + (tokens.expiresIn ?? 300)) * 1000,
  };
}

function userFrom(session: Session): User {
  const claims = decode(session.idToken ?? session.accessToken);
  return {
    id: String(claims.sub ?? ""),
    email: claims.email as string | undefined,
    name: (claims.given_name as string | undefined) ?? (claims.name as string | undefined),
  };
}

export const useAuth = create<AuthState>((set, get) => ({
  ready: false,
  session: null,
  user: null,

  async restore() {
    const refreshToken = await SecureStore.getItemAsync(REFRESH_KEY);
    if (refreshToken) {
      try {
        await refresh(refreshToken);
      } catch {
        await SecureStore.deleteItemAsync(REFRESH_KEY);
      }
    }
    set({ ready: true });
  },

  async signedIn(tokens) {
    const session = toSession(tokens);
    if (session.refreshToken) await SecureStore.setItemAsync(REFRESH_KEY, session.refreshToken);
    set({ session, user: userFrom(session) });
  },

  async signOut() {
    const refreshToken = get().session?.refreshToken;
    set({ session: null, user: null });
    await SecureStore.deleteItemAsync(REFRESH_KEY);
    if (refreshToken) {
      try {
        await AuthSession.revokeAsync({ token: refreshToken, clientId: config.authClientId }, await getDiscovery());
      } catch {
        // already signed out locally; the server session simply expires
      }
    }
  },
}));

let refreshing: Promise<void> | null = null;

async function refresh(refreshToken: string) {
  const tokens = await AuthSession.refreshAsync(
    { clientId: config.authClientId, refreshToken, scopes },
    await getDiscovery(),
  );
  // Keycloak may rotate the refresh token; keep the old one if it doesn't
  tokens.refreshToken ??= refreshToken;
  await useAuth.getState().signedIn(tokens);
}

/** A valid access token, refreshed shortly before it expires; null when signed out. */
export async function getAccessToken(): Promise<string | null> {
  const session = useAuth.getState().session;
  if (!session) return null;
  if (Date.now() < session.expiresAt - 60_000 || !session.refreshToken) return session.accessToken;
  refreshing ??= refresh(session.refreshToken)
    .catch(() => useAuth.getState().signOut())
    .finally(() => {
      refreshing = null;
    });
  await refreshing;
  return useAuth.getState().session?.accessToken ?? null;
}
