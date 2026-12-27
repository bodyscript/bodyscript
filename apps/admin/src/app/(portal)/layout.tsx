import { LogOut } from "lucide-react";
import { Suspense } from "react";

import { auth } from "@/auth";
import { Logo } from "@/components/shell/logo";
import { Nav } from "@/components/shell/nav";

import { signOutEverywhere } from "./actions";

async function SignedInAs() {
  const session = await auth();
  const name = session?.user?.name ?? session?.user?.email ?? "Admin";
  return (
    <div className="flex items-center gap-3 lg:border-t lg:border-sidebar-border lg:pt-4">
      <div className="hidden min-w-0 flex-1 lg:block">
        <p className="truncate text-sm font-medium text-white">{name}</p>
        {session?.user?.email && session.user.email !== name ? (
          <p className="truncate text-xs text-secondary/60">{session.user.email}</p>
        ) : null}
      </div>
      <form action={signOutEverywhere}>
        <button
          type="submit"
          className="flex items-center gap-2 rounded-lg px-2 py-2 text-sm text-secondary/80 outline-none hover:bg-sidebar-accent hover:text-white focus-visible:ring-2 focus-visible:ring-lime"
        >
          <LogOut className="size-4" aria-hidden />
          <span className="max-lg:sr-only">Sign out</span>
        </button>
      </form>
    </div>
  );
}

export default function PortalLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="lg:grid lg:min-h-screen lg:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="sticky top-0 z-20 flex items-center justify-between gap-2 bg-sidebar px-3 py-3 sm:gap-4 sm:px-4 lg:h-screen lg:flex-col lg:items-stretch lg:justify-start lg:gap-8 lg:px-4 lg:py-6">
        <div className="lg:px-2">
          <Logo />
        </div>
        <div className="flex-1 max-lg:flex max-lg:justify-center">
          <Nav />
        </div>
        <Suspense fallback={<div className="h-10" />}>
          <SignedInAs />
        </Suspense>
      </aside>
      <main className="min-w-0 px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
