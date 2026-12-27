/**
 * Decides what the router does with an address that opens the app. After sign-in, Android sends `bodyscript://auth?…`
 * both to the sign-in code (lib/auth.ts, sign-in.tsx) and to the router. It is not a page, so the router ignores it.
 */
export function redirectSystemPath({ path, initial }: { path: string; initial: boolean }): string | null {
  if (/^(bodyscript:)?\/*auth([/?#]|$)/.test(path)) {
    // `initial`: Android closed the app while the browser was open, so start at the beginning
    return initial ? "/" : null;
  }
  return path;
}
