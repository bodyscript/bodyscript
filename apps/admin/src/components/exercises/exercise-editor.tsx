"use client";

import type { Schemas } from "@bodyscript/api-client";
import Image from "next/image";
import { useId, useState, useTransition } from "react";
import { toast } from "sonner";

import { saveExercise } from "@/app/(portal)/exercises/actions";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";

type Exercise = Schemas["ExerciseOut"];
type Level = "beginner" | "intermediate";

const MAX_STEPS = 20;
const MAX_STEP = 600;

function steps(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export function ExerciseEditor({ exercise }: { exercise: Exercise }) {
  const [open, setOpen] = useState(false);
  // A new key each time the panel opens resets the form to the saved values, without blanking it while it closes.
  const [opened, setOpened] = useState(0);
  function change(next: boolean) {
    if (next) setOpened((count) => count + 1);
    setOpen(next);
  }
  return (
    <Sheet open={open} onOpenChange={change}>
      <SheetTrigger render={<Button variant="outline" size="sm" aria-label={`Edit ${exercise.name}`} />}>Edit</SheetTrigger>
      <SheetContent className="w-full gap-0 overflow-y-auto bg-background sm:max-w-lg">
        <EditForm key={opened} exercise={exercise} onDone={() => setOpen(false)} />
      </SheetContent>
    </Sheet>
  );
}

function EditForm({ exercise, onDone }: { exercise: Exercise; onDone: () => void }) {
  const id = useId();
  const [enabled, setEnabled] = useState(exercise.enabled);
  const [homeOk, setHomeOk] = useState(exercise.home_ok);
  const [level, setLevel] = useState<Level>(exercise.level === "intermediate" ? "intermediate" : "beginner");
  const [text, setText] = useState(exercise.instructions.join("\n"));
  const [pending, startTransition] = useTransition();

  const lines = steps(text);
  const longest = lines.reduce((max, line) => Math.max(max, line.length), 0);
  const problem =
    lines.length === 0
      ? "Add at least one step."
      : lines.length > MAX_STEPS
        ? `Keep it to ${MAX_STEPS} steps or fewer.`
        : longest > MAX_STEP
          ? `One step is ${longest} characters. Keep each under ${MAX_STEP}.`
          : lines.some((line) => line.length < 3)
            ? "Each step needs at least 3 characters."
            : null;

  function save(event: React.FormEvent) {
    event.preventDefault();
    if (problem) return;
    startTransition(async () => {
      const result = await saveExercise({ id: exercise.id, enabled, level, homeOk, instructions: lines });
      if (result.ok) {
        toast.success(result.message);
        onDone();
      } else {
        toast.error(result.message);
      }
    });
  }

  return (
    <form onSubmit={save} className="flex min-h-full flex-col">
      <SheetHeader className="gap-1 border-b border-border p-6 pr-12">
        <SheetTitle className="text-xl font-semibold text-forest">{exercise.name}</SheetTitle>
        <SheetDescription>
          {exercise.equipment} · {exercise.muscles.join(", ")}
        </SheetDescription>
      </SheetHeader>

      <div className="flex flex-col gap-7 p-6">
        {exercise.images.length > 0 ? (
          <div className="grid grid-cols-2 gap-3">
            {exercise.images.slice(0, 2).map((src, index) => (
              <figure key={src} className="overflow-hidden rounded-xl border border-border bg-card">
                <Image src={src} alt="" width={240} height={180} className="aspect-4/3 w-full object-cover" />
                <figcaption className="px-3 py-1.5 text-xs text-muted-foreground">{index === 0 ? "Start" : "Finish"}</figcaption>
              </figure>
            ))}
          </div>
        ) : null}

        <div className="flex flex-col gap-4">
          <Toggle
            id={`${id}-enabled`}
            label="Use in plans"
            hint={enabled ? "New plans can pick this exercise." : "Turned off: new plans skip it. Plans already made keep it."}
            checked={enabled}
            onChange={setEnabled}
          />
          <Toggle
            id={`${id}-home`}
            label="Can be done at home"
            hint="Home plans only choose exercises marked like this."
            checked={homeOk}
            onChange={setHomeOk}
          />
        </div>

        <fieldset>
          <legend className="mb-2 text-sm font-medium text-forest">Level</legend>
          <div className="grid grid-cols-2 gap-1 rounded-xl bg-secondary p-1">
            {(["beginner", "intermediate"] as const).map((value) => (
              <label
                key={value}
                className={cn(
                  "flex h-9 cursor-pointer items-center justify-center rounded-lg text-sm font-medium transition-colors has-focus-visible:ring-2 has-focus-visible:ring-ring",
                  level === value ? "bg-card text-forest shadow-sm" : "text-muted-foreground hover:text-forest",
                )}
              >
                <input
                  type="radio"
                  name="level"
                  value={value}
                  checked={level === value}
                  onChange={() => setLevel(value)}
                  className="sr-only"
                />
                {value === "beginner" ? "Beginner" : "Intermediate"}
              </label>
            ))}
          </div>
          <p className="mt-2 text-[13px] text-muted-foreground">Beginners only get beginner exercises.</p>
        </fieldset>

        <div>
          <div className="mb-2 flex items-baseline justify-between">
            <label htmlFor={`${id}-steps`} className="text-sm font-medium text-forest">
              How to do it
            </label>
            <span className={cn("tabular text-[13px]", lines.length > MAX_STEPS ? "text-destructive" : "text-muted-foreground")}>
              {lines.length} of {MAX_STEPS} steps
            </span>
          </div>
          <textarea
            id={`${id}-steps`}
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={10}
            aria-invalid={problem ? true : undefined}
            aria-describedby={`${id}-steps-hint`}
            className="w-full rounded-xl border border-input bg-card px-3.5 py-3 text-sm leading-relaxed outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30 aria-invalid:border-destructive"
          />
          <p id={`${id}-steps-hint`} className={cn("mt-1.5 text-[13px]", problem ? "text-destructive" : "text-muted-foreground")}>
            {problem ?? "One step per line. The app shows them as a numbered list."}
          </p>
        </div>
      </div>

      <SheetFooter className="mt-auto flex-row justify-end gap-2 border-t border-border bg-background p-4">
        <Button type="button" variant="outline" onClick={onDone} disabled={pending}>
          Cancel
        </Button>
        <Button type="submit" disabled={pending || problem !== null}>
          {pending ? "Saving…" : "Save changes"}
        </Button>
      </SheetFooter>
    </form>
  );
}

function Toggle({
  id,
  label,
  hint,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  hint: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <div className="flex items-start justify-between gap-6 rounded-xl border border-border bg-card px-4 py-3.5">
      <div>
        <label id={`${id}-label`} htmlFor={id} className="text-sm font-medium text-forest">
          {label}
        </label>
        <p id={`${id}-hint`} className="mt-0.5 text-[13px] text-muted-foreground">
          {hint}
        </p>
      </div>
      <Switch
        id={id}
        checked={checked}
        onCheckedChange={onChange}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-hint`}
        className="mt-0.5"
      />
    </div>
  );
}
