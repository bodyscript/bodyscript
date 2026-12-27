"use client";

import { Dumbbell, LayoutDashboard, ScanLine, UsersRound, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const ITEMS: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/scans", label: "Scans", icon: ScanLine },
  { href: "/exercises", label: "Exercises", icon: Dumbbell },
  { href: "/users", label: "Users", icon: UsersRound },
];

export function Nav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Sections" className="flex gap-1 lg:flex-col">
      {ITEMS.map(({ href, label, icon: Icon }) => {
        const current = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            title={label}
            className={cn(
              "flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm sm:px-3 font-medium text-secondary/80 outline-none",
              "hover:bg-sidebar-accent hover:text-white focus-visible:ring-2 focus-visible:ring-lime",
              current && "bg-sidebar-accent text-white",
            )}
          >
            <Icon className={cn("size-[18px]", current ? "text-lime" : "text-secondary/60")} aria-hidden />
            {/* Phones show icons only; tablets add the current page's name; the sidebar shows all. */}
            <span className={cn(current ? "max-sm:sr-only" : "max-lg:sr-only")}>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
