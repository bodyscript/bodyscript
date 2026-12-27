"use client";

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart";

const config = { uploads: { label: "Uploads", color: "var(--chart-1)" } } satisfies ChartConfig;

const dayMonth = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });

export function UploadsChart({ daily }: { daily: Record<string, number> }) {
  const data = Object.entries(daily).map(([day, uploads]) => ({
    day,
    label: dayMonth.format(new Date(`${day}T00:00:00Z`)),
    uploads,
  }));
  return (
    <ChartContainer config={config} className="aspect-auto h-56 w-full">
      <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -20 }} accessibilityLayer>
        <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 3" />
        <XAxis dataKey="label" tickLine={false} axisLine={false} interval={6} tickMargin={8} fontSize={12} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={44} fontSize={12} />
        <ChartTooltip cursor={{ fill: "var(--secondary)" }} content={<ChartTooltipContent hideIndicator />} />
        <Bar dataKey="uploads" fill="var(--color-uploads)" radius={[4, 4, 0, 0]} maxBarSize={18} />
      </BarChart>
    </ChartContainer>
  );
}
