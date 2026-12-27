"use client";

import { Ban, KeyRound, MoreHorizontal, ScanLine, UserCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { changeUser } from "@/app/(portal)/users/actions";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

type Action = "enable" | "disable" | "password_reset";

const CONFIRM: Record<Exclude<Action, "enable">, { title: string; body: (who: string) => string; button: string }> = {
  disable: {
    title: "Disable this account?",
    body: (who) =>
      `${who} will be signed out of the app straight away and won't be able to sign in until the account is enabled again. Their scans and plans are kept.`,
    button: "Disable account",
  },
  password_reset: {
    title: "Send a password reset email?",
    body: (who) => `${who} will get an email with a link to choose a new password. Their current password keeps working until they do.`,
    button: "Send email",
  },
};

export function UserActions({ id, who, enabled, isSelf }: { id: string; who: string; enabled: boolean; isSelf: boolean }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState<Exclude<Action, "enable"> | null>(null);
  const [pending, startTransition] = useTransition();

  function run(action: Action) {
    startTransition(async () => {
      const result = await changeUser({ userId: id, action });
      if (result.ok) toast.success(result.message);
      else toast.error(result.message);
      setConfirming(null);
    });
  }

  const dialog = confirming ? CONFIRM[confirming] : null;

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button variant="ghost" size="icon-sm" aria-label={`Actions for ${who}`} disabled={pending}>
              <MoreHorizontal />
            </Button>
          }
        />
        <DropdownMenuContent align="end" className="w-60">
          <DropdownMenuItem onClick={() => router.push(`/scans?user=${encodeURIComponent(id)}`)}>
            <ScanLine /> View their scans
          </DropdownMenuItem>
          {enabled ? (
            <DropdownMenuItem onClick={() => setConfirming("password_reset")}>
              <KeyRound /> Send password reset
            </DropdownMenuItem>
          ) : null}
          <DropdownMenuSeparator />
          {enabled ? (
            <DropdownMenuItem variant="destructive" disabled={isSelf} onClick={() => setConfirming("disable")}>
              <Ban /> {isSelf ? "You can't disable yourself" : "Disable account"}
            </DropdownMenuItem>
          ) : (
            <DropdownMenuItem onClick={() => run("enable")}>
              <UserCheck /> Enable account
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>

      <AlertDialog open={confirming !== null} onOpenChange={(open) => !open && !pending && setConfirming(null)}>
        <AlertDialogContent>
          {dialog ? (
            <>
              <AlertDialogHeader>
                <AlertDialogTitle>{dialog.title}</AlertDialogTitle>
                <AlertDialogDescription>{dialog.body(who)}</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
                <AlertDialogAction
                  variant={confirming === "disable" ? "destructive" : "default"}
                  disabled={pending}
                  onClick={() => confirming && run(confirming)}
                >
                  {pending ? "Working…" : dialog.button}
                </AlertDialogAction>
              </AlertDialogFooter>
            </>
          ) : null}
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
