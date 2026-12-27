import type { Plan } from "@bodyscript/api-client";

import turkish from "@/locales/exercises.tr.json";

type Exercise = Plan["days"][number]["exercises"][number];

/** Plans name exercises from our fixed catalog, in English. The Turkish texts are looked up by that name. */
const TURKISH: Record<string, { name: string; steps: string[] } | undefined> = turkish;

export function exerciseText(exercise: Exercise, language: string) {
  const instructions = exercise.instructions ?? [];
  const translated = language === "tr" ? TURKISH[exercise.name] : undefined;
  // the English name stays visible: machines and videos often use it
  if (translated) return { name: translated.name, english: exercise.name, instructions: translated.steps };
  return { name: exercise.name, english: undefined, instructions };
}
