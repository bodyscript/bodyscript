import { colors } from "@bodyscript/brand";
import { useFont } from "react-native-skia";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Text, View } from "react-native";
import { CartesianChart, Line, Scatter } from "victory-native";

import { Body, Caption, Card, Chip, Heading, Notice, Screen, Title } from "@/components/ui";
import { formatDate } from "@/lib/i18n";
import { type Insight, useProgress } from "@/lib/queries";

const METRICS = ["weight_kg", "pbf_percent", "smm_kg"] as const;
type Metric = (typeof METRICS)[number];
const UNIT: Record<Metric, string> = { weight_kg: "kg", pbf_percent: "%", smm_kg: "kg" };

export default function ProgressTab() {
  const { t, i18n } = useTranslation();
  const progress = useProgress();
  const [metric, setMetric] = useState<Metric>("weight_kg");
  const font = useFont(require("@expo-google-fonts/inter/400Regular/Inter_400Regular.ttf"), 11);
  const data = progress.data;
  const points = (data?.measurements ?? []).map((m, index) => ({ index, value: m[metric], date: m.measured_at }));

  return (
    <Screen>
      <Title>{t("progress.title")}</Title>
      {progress.isLoading ? (
        <ActivityIndicator color={colors.green} />
      ) : !data || data.measurements.length === 0 ? (
        <Card>
          <Body className="text-muted">{t("progress.empty")}</Body>
        </Card>
      ) : (
        <>
          <View className="flex-row gap-2">
            {METRICS.map((key) => (
              <Chip key={key} label={t(`progress.chart.${key}`)} selected={metric === key} onPress={() => setMetric(key)} />
            ))}
          </View>
          <Card>
            {points.length > 1 ? (
              // drawn once the font is ready: the chart doesn't repaint when it arrives later
              <View style={{ height: 220 }}>
                {font ? (
                <CartesianChart
                  data={points}
                  xKey="index"
                  yKeys={["value"]}
                  domainPadding={{ left: 16, right: 16, top: 24, bottom: 24 }}
                  xAxis={{
                    font,
                    labelColor: colors.muted,
                    lineColor: colors.line,
                    tickValues: points.length <= 6 ? points.map((p) => p.index) : undefined,
                    tickCount: 5,
                    formatXLabel: (index) => {
                      const date = points[Math.round(Number(index))]?.date;
                      return date ? formatDate(date, i18n.language).replace(/\s\d{4}$/, "") : "";
                    },
                  }}
                  yAxis={[{ font, labelColor: colors.muted, lineColor: colors.line, tickCount: 4, formatYLabel: (v) => String(Math.round(Number(v) * 10) / 10) }]}
                >
                  {({ points: chart }) => (
                    <>
                      <Line points={chart.value} color={colors.green} strokeWidth={3} curveType="natural" animate={{ type: "timing", duration: 300 }} />
                      <Scatter points={chart.value} color={colors.forest} radius={4} />
                    </>
                  )}
                </CartesianChart>
                ) : null}
              </View>
            ) : (
              <Body className="text-muted">{t("progress.oneScan")}</Body>
            )}
            <Text className="font-inter-bold text-2xl text-forest">
              {points.at(-1)?.value} <Text className="font-inter-medium text-base text-muted">{UNIT[metric]}</Text>
            </Text>
          </Card>

          {data.change_since_previous && (
            <View className="flex-row gap-2">
              <Change label={t("progress.sincePrevious")} value={data.change_since_previous[metric]} unit={UNIT[metric]} metric={metric} />
              {data.change_since_first && data.measurements.length > 2 ? (
                <Change label={t("progress.sinceFirst")} value={data.change_since_first[metric]} unit={UNIT[metric]} metric={metric} />
              ) : null}
            </View>
          )}

          {data.insights.length > 0 && (
            <Card>
              {(data.insights as Insight[]).map((insight) => (
                <Body key={insight.code}>• {t(`progress.insights.${insight.code}`, { value: Math.abs(insight.value ?? 0) })}</Body>
              ))}
            </Card>
          )}

          {data.next_adjustment && (
            <Card>
              <Heading>{t("progress.nextPlan")}</Heading>
              <Notice tone={data.next_adjustment.adjustment_percent ? "warning" : "info"}>
                {t(`progress.reasons.${data.next_adjustment.reason}`)}
              </Notice>
            </Card>
          )}
        </>
      )}
    </Screen>
  );
}

/** A change, coloured by whether it's good news: less fat is good, more muscle is good, weight is neutral. */
function Change({ label, value, unit, metric }: { label: string; value: number | undefined; unit: string; metric: Metric }) {
  if (value == null) return null;
  const good = metric === "smm_kg" ? value > 0 : metric === "pbf_percent" ? value < 0 : null;
  const tone = value === 0 || good === null ? "text-forest" : good ? "text-green" : "text-danger";
  return (
    <View className="flex-1 rounded-md bg-white px-3 py-3">
      <Caption>{label}</Caption>
      <Text className={`mt-0.5 font-inter-bold text-xl ${tone}`}>
        {value > 0 ? "+" : ""}
        {value} {unit}
      </Text>
    </View>
  );
}
