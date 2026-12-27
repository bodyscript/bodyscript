import type { Metadata } from "next";
import { Suspense } from "react";

import { signIn } from "@/auth";
import { Logo } from "@/components/shell/logo";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Sign in" };

const MESSAGES: Record<string, string> = {
  "not-admin": "This account can use the BodyScript app but not the admin portal. Sign in with an admin account.",
  AccessDenied: "This account can use the BodyScript app but not the admin portal. Sign in with an admin account.",
  Configuration: "Sign-in isn't set up correctly on this server. Check the portal's Keycloak settings.",
};
const FALLBACK = "Sign-in didn't finish. Try again.";

async function SignInError({ searchParams }: { searchParams: PageProps<"/signin">["searchParams"] }) {
  const { error } = await searchParams;
  if (!error || Array.isArray(error)) return null;
  return (
    <p role="alert" className="rounded-lg bg-danger-soft px-4 py-3 text-sm text-destructive">
      {MESSAGES[error] ?? FALLBACK}
    </p>
  );
}

/** Only the path of where to go next is kept, so a crafted link can't send someone to another site. */
function localPath(value: FormDataEntryValue | null): string {
  if (typeof value !== "string" || !value) return "/";
  const { pathname, search } = new URL(value, "http://portal.invalid");
  return pathname.startsWith("/signin") ? "/" : `${pathname}${search}`;
}

async function continueWithKeycloak(form: FormData) {
  "use server";
  // a new prompt every time: an admin signing out and back in may want a different account
  await signIn("keycloak", { redirectTo: localPath(form.get("next")) }, { prompt: "login" });
}

function ContinueButton({ disabled }: { disabled?: boolean }) {
  return (
    <Button type="submit" size="lg" className="h-11 w-full text-[15px]" disabled={disabled}>
      Continue to sign in
    </Button>
  );
}

async function SignInForm({ searchParams }: { searchParams: PageProps<"/signin">["searchParams"] }) {
  const { callbackUrl } = await searchParams;
  return (
    <form action={continueWithKeycloak}>
      {typeof callbackUrl === "string" ? <input type="hidden" name="next" value={callbackUrl} /> : null}
      <ContinueButton />
    </form>
  );
}

export default function SignInPage({ searchParams }: PageProps<"/signin">) {
  return (
    <main className="grid min-h-screen lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <section className="flex flex-col justify-between bg-forest p-8 text-secondary lg:p-12">
        <Logo />
        <div className="hidden max-w-sm lg:block">
          <p className="text-3xl leading-tight font-semibold text-white">Every scan, exercise and account in one place.</p>
          <p className="mt-4 text-sm leading-relaxed text-secondary/80">
            For BodyScript admins. People&apos;s body values and sheets stay private: the portal shows how scans move
            through the pipeline, not what they contain.
          </p>
        </div>
      </section>

      <section className="flex items-center justify-center px-6 py-16">
        <div className="flex w-full max-w-sm flex-col gap-6">
          <div>
            <h1 className="text-[28px] leading-tight font-bold tracking-tight text-forest">Sign in</h1>
            <p className="mt-2 text-sm text-muted-foreground">Use your BodyScript admin account.</p>
          </div>
          <Suspense>
            <SignInError searchParams={searchParams} />
          </Suspense>
          <Suspense fallback={<ContinueButton disabled />}>
            <SignInForm searchParams={searchParams} />
          </Suspense>
          <p className="text-xs leading-relaxed text-muted-foreground">
            You&apos;ll enter your email and password on the BodyScript sign-in page, then come straight back here.
          </p>
        </div>
      </section>
    </main>
  );
}
