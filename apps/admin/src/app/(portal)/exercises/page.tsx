import type { Metadata } from "next";
import Image from "next/image";
import { Suspense } from "react";

import { EmptyRow, Pager, SearchForm, one, pageNumber } from "@/components/common/list-controls";
import { PageHeader } from "@/components/common/page-header";
import { TableSkeleton } from "@/components/common/table-skeleton";
import { ExerciseEditor } from "@/components/exercises/exercise-editor";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { load, serverApi } from "@/lib/api";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Exercises" };

const PAGE_SIZE = 25;
const LEVELS = ["beginner", "intermediate"];
const PLACES: Record<string, string> = { home: "Works at home", gym: "Gym only" };

const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export default function ExercisesPage({ searchParams }: PageProps<"/exercises">) {
  return (
    <>
      <PageHeader
        title="Exercise catalog"
        description="The exercises gym and home plans are built from. Turn one off to keep it out of new plans, or fix its level and steps."
      />
      <Suspense fallback={<TableSkeleton rows={8} />}>
        <Catalog searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function Catalog({ searchParams }: { searchParams: PageProps<"/exercises">["searchParams"] }) {
  const query = await searchParams;
  const api = await serverApi();
  const [stats, muscles] = await Promise.all([
    load(api.catalog.GET("/v1/admin/catalog/stats")),
    load(api.catalog.GET("/v1/catalog/muscles")),
  ]);
  const equipmentOptions = Object.keys(stats.by_equipment).sort();

  // Only values the catalog knows are passed on, so a hand-edited URL can't ask for something odd.
  const pick = (value: string | undefined, allowed: string[]) => (value && allowed.includes(value) ? value : undefined);
  const params = {
    q: one(query.q)?.slice(0, 80),
    level: pick(one(query.level), LEVELS),
    equipment: pick(one(query.equipment), equipmentOptions),
    muscle: pick(one(query.muscle), muscles),
    place: pick(one(query.place), Object.keys(PLACES)),
  };
  const page = pageNumber(query.page);

  const exercises = await load(
    api.catalog.GET("/v1/catalog/exercises", {
      params: {
        query: {
          q: params.q,
          level: params.level,
          equipment: params.equipment,
          muscle: params.muscle,
          home_ok: params.place ? params.place === "home" : undefined,
          include_disabled: true,
          limit: PAGE_SIZE,
          offset: (page - 1) * PAGE_SIZE,
        },
      },
    }),
  );
  const filtered = Object.values(params).some(Boolean);

  return (
    <>
      <SearchForm path="/exercises" params={params} label="Search exercises" placeholder="Search by name">
        <Choice name="level" label="Level" value={params.level} options={LEVELS.map((value) => [value, capitalise(value)])} />
        <Choice
          name="equipment"
          label="Equipment"
          value={params.equipment}
          options={equipmentOptions.map((value) => [value, capitalise(value)])}
        />
        <Choice name="muscle" label="Muscle" value={params.muscle} options={muscles.map((value) => [value, capitalise(value)])} />
        <Choice name="place" label="Where" value={params.place} options={Object.entries(PLACES)} />
      </SearchForm>
      <p className="tabular mt-3 text-sm text-muted-foreground">
        {stats.enabled} of {stats.total} exercises are used in plans.
        {stats.total > stats.enabled ? ` ${stats.total - stats.enabled} turned off.` : ""}
      </p>

      <div className="mt-4 overflow-hidden rounded-2xl border border-border bg-card">
        <Table>
          <TableHeader className="bg-secondary/60">
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Exercise</TableHead>
              <TableHead>Level</TableHead>
              <TableHead>Equipment</TableHead>
              <TableHead>In plans</TableHead>
              <TableHead className="w-20 pr-5">
                <span className="sr-only">Edit</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {exercises.items.length === 0 ? (
              <EmptyRow columns={5}>
                {filtered ? "No exercises match these filters. Try fewer of them." : "The catalog is empty."}
              </EmptyRow>
            ) : (
              exercises.items.map((exercise) => (
                <TableRow key={exercise.id} className={cn(!exercise.enabled && "bg-secondary/25")}>
                  <TableCell className="py-2.5 pl-5 whitespace-normal">
                    <div className="flex items-center gap-3">
                      {exercise.images[0] ? (
                        <Image
                          src={exercise.images[0]}
                          alt=""
                          width={48}
                          height={48}
                          className={cn("size-12 shrink-0 rounded-lg border border-border object-cover", !exercise.enabled && "opacity-50")}
                        />
                      ) : (
                        <span className="size-12 shrink-0 rounded-lg bg-secondary" />
                      )}
                      <div className="min-w-0">
                        <p className="font-medium text-forest">{exercise.name}</p>
                        <p className="text-[13px] text-muted-foreground">
                          {exercise.muscles.map(capitalise).join(", ")}
                          {exercise.home_ok ? " · works at home" : ""}
                        </p>
                      </div>
                    </div>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{capitalise(exercise.level)}</TableCell>
                  <TableCell className="text-muted-foreground">{capitalise(exercise.equipment)}</TableCell>
                  <TableCell>
                    <span
                      className={cn(
                        "inline-flex h-6 items-center rounded-full px-2.5 text-xs font-medium",
                        exercise.enabled ? "bg-primary/12 text-primary" : "border border-border text-muted-foreground",
                      )}
                    >
                      {exercise.enabled ? "Used" : "Turned off"}
                    </span>
                  </TableCell>
                  <TableCell className="pr-5 text-right">
                    <ExerciseEditor exercise={exercise} />
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <Pager path="/exercises" params={params} page={page} pageSize={PAGE_SIZE} total={exercises.total} />
    </>
  );
}

/** A native select inside the GET form: picking a value and pressing Search filters the list. */
function Choice({
  name,
  label,
  value,
  options,
}: {
  name: string;
  label: string;
  value: string | undefined;
  options: [string, string][];
}) {
  return (
    <label className="relative">
      <span className="sr-only">{label}</span>
      <select
        name={name}
        defaultValue={value ?? ""}
        className={cn(
          "h-10 appearance-none rounded-lg border border-input bg-card pr-8 pl-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30",
          value ? "border-primary/60 text-forest" : "text-muted-foreground",
        )}
      >
        <option value="">{`Any ${label.toLowerCase()}`}</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
      <svg
        aria-hidden
        viewBox="0 0 16 16"
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      >
        <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </label>
  );
}
