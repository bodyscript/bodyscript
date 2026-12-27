import type { Schemas } from "@bodyscript/api-client";
import { useTranslation } from "react-i18next";
import { View } from "react-native";

import { Caption, Heading, Stat } from "@/components/ui";

/** Weight, body fat and muscle from one scan. */
export function BodyStats({ values }: { values: Schemas["InBodyValues"] | null | undefined }) {
  const { t } = useTranslation();
  return (
    <View className="flex-row gap-2">
      <Stat label={t("short.weight_kg")} value={values?.weight_kg} unit="kg" />
      <Stat label={t("short.pbf_percent")} value={values?.pbf_percent} unit="%" />
      <Stat label={t("short.smm_kg")} value={values?.smm_kg} unit="kg" />
    </View>
  );
}

export function Targets({ nutrition }: { nutrition: Schemas["NutritionTargets"] | null | undefined }) {
  const { t } = useTranslation();
  if (!nutrition) return null;
  return (
    <View className="gap-2">
      <Heading>{t("home.dailyTargets")}</Heading>
      <View className="flex-row gap-2">
        <Stat label={t("nutrition.calories")} value={nutrition.calories_kcal} unit="kcal" />
        <Stat label={t("nutrition.protein")} value={nutrition.protein_g} unit="g" />
      </View>
      <View className="flex-row gap-2">
        <Stat label={t("nutrition.carbs")} value={nutrition.carbs_g} unit="g" />
        <Stat label={t("nutrition.fat")} value={nutrition.fat_g} unit="g" />
      </View>
      {nutrition.adjustment_percent ? (
        <Caption>{t("nutrition.adjusted", { value: nutrition.adjustment_percent > 0 ? `+${nutrition.adjustment_percent}` : nutrition.adjustment_percent })}</Caption>
      ) : null}
    </View>
  );
}
