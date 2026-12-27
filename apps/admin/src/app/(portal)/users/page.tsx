import type { Metadata } from "next";
import { Suspense } from "react";

import { auth } from "@/auth";
import { EmptyRow, Pager, SearchForm, one, pageNumber } from "@/components/common/list-controls";
import { PageHeader } from "@/components/common/page-header";
import { TableSkeleton } from "@/components/common/table-skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { UserActions } from "@/components/users/user-actions";
import { load, serverApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Users" };

const PAGE_SIZE = 25;
const LANGUAGE: Record<string, string> = { en: "English", tr: "Turkish" };

export default function UsersPage({ searchParams }: PageProps<"/users">) {
  return (
    <>
      <PageHeader
        title="Users"
        description="Everyone with a BodyScript account. Disable an account to sign it out everywhere, or send a password reset."
      />
      <Suspense fallback={<TableSkeleton />}>
        <UsersList searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function UsersList({ searchParams }: { searchParams: PageProps<"/users">["searchParams"] }) {
  const query = await searchParams;
  const params = { q: one(query.q) };
  const page = pageNumber(query.page);

  const [api, session] = await Promise.all([serverApi(), auth()]);
  const users = await load(
    api.profile.GET("/v1/admin/users", {
      params: { query: { q: params.q, offset: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE } },
    }),
  );

  return (
    <>
      <SearchForm path="/users" params={params} label="Search users" placeholder="Search by name or email" />

      <div className="mt-5 overflow-hidden rounded-2xl border border-border bg-card">
        <Table>
          <TableHeader className="bg-secondary/60">
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Person</TableHead>
              <TableHead>Account</TableHead>
              <TableHead>Onboarding</TableHead>
              <TableHead>App language</TableHead>
              <TableHead>Joined</TableHead>
              <TableHead className="w-12 pr-5">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {users.items.length === 0 ? (
              <EmptyRow columns={6}>
                {params.q ? `No one matches “${params.q}”. Try part of their email instead.` : "No accounts yet."}
              </EmptyRow>
            ) : (
              users.items.map((user) => {
                const who = user.name ?? user.email ?? "This person";
                return (
                  <TableRow key={user.id} className={cn(!user.enabled && "bg-secondary/25")}>
                    <TableCell className="py-3 pl-5">
                      <p className="font-medium text-forest">{user.name ?? "No name given"}</p>
                      <p className="text-[13px] text-muted-foreground">{user.email}</p>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className={cn(
                            "inline-flex h-6 items-center rounded-full px-2.5 text-xs font-medium",
                            user.enabled ? "bg-primary/12 text-primary" : "bg-danger-soft text-destructive",
                          )}
                        >
                          {user.enabled ? "Active" : "Disabled"}
                        </span>
                        {user.is_admin ? (
                          <span className="inline-flex h-6 items-center rounded-full bg-forest px-2.5 text-xs font-medium text-lime">
                            Admin
                          </span>
                        ) : null}
                      </div>
                    </TableCell>
                    <TableCell className="text-muted-foreground">{user.onboarded ? "Finished" : "Not yet"}</TableCell>
                    <TableCell className="text-muted-foreground">{user.language ? LANGUAGE[user.language] : "–"}</TableCell>
                    <TableCell className="tabular text-muted-foreground">{formatDate(user.created_at)}</TableCell>
                    <TableCell className="pr-5 text-right">
                      <UserActions id={user.id} who={who} enabled={user.enabled} isSelf={user.id === session?.user?.id} />
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>
      <Pager path="/users" params={params} page={page} pageSize={PAGE_SIZE} total={users.total} />
    </>
  );
}
