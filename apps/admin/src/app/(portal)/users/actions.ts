"use server";

import { refresh } from "next/cache";
import { z } from "zod";

import { attempt, serverApi, type ActionResult } from "@/lib/api";

const Input = z.object({
  userId: z.string().min(1).max(64),
  action: z.enum(["enable", "disable", "password_reset"]),
});

const DONE: Record<z.infer<typeof Input>["action"], string> = {
  enable: "Account enabled. They can sign in again.",
  disable: "Account disabled and signed out everywhere.",
  password_reset: "Password reset email sent.",
};

export async function changeUser(input: z.input<typeof Input>): Promise<ActionResult> {
  const parsed = Input.safeParse(input);
  if (!parsed.success) return { ok: false, message: "That action isn't available." };
  const { userId, action } = parsed.data;
  const api = await serverApi();
  const result = await attempt(
    api.profile.POST("/v1/admin/users/{user_id}", { params: { path: { user_id: userId } }, body: { action } }),
  );
  if (!result.ok) return result;
  refresh();
  return { ok: true, message: DONE[action] };
}
