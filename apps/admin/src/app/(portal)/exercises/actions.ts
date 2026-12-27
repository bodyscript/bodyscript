"use server";

import { refresh } from "next/cache";
import { z } from "zod";

import { attempt, serverApi, type ActionResult } from "@/lib/api";

/** The same limits the catalog service enforces, so most mistakes are caught before the call. */
const Edit = z.object({
  id: z.string().min(1).max(120),
  enabled: z.boolean(),
  level: z.enum(["beginner", "intermediate"]),
  homeOk: z.boolean(),
  instructions: z
    .array(z.string().trim().min(3, "Each step needs at least 3 characters.").max(600, "Keep each step under 600 characters."))
    .min(1, "Add at least one step.")
    .max(20, "Keep it to 20 steps or fewer."),
});

export type ExerciseEdit = z.input<typeof Edit>;

export async function saveExercise(input: ExerciseEdit): Promise<ActionResult> {
  const parsed = Edit.safeParse(input);
  if (!parsed.success) return { ok: false, message: parsed.error.issues[0]?.message ?? "Check the form and try again." };
  const { id, enabled, level, homeOk, instructions } = parsed.data;
  const api = await serverApi();
  const result = await attempt(
    api.catalog.PATCH("/v1/admin/catalog/exercises/{exercise_id}", {
      params: { path: { exercise_id: id } },
      body: { enabled, level, home_ok: homeOk, instructions },
    }),
  );
  if (!result.ok) return result;
  refresh();
  return { ok: true, message: "Exercise saved. New plans use the change straight away." };
}
