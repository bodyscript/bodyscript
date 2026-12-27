import type { Answers } from "@bodyscript/api-client";
import { Minus, Plus } from "lucide-react-native";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, Text, View } from "react-native";

import { colors } from "@bodyscript/brand";
import { Button, Chip, Choices, Field, Loading, Notice } from "@/components/ui";
import { useOptions } from "@/lib/queries";

type Draft = Partial<Answers>;
const SINGLE = ["goal", "activity", "experience", "equipment", "diet"] as const;

/** The questionnaire. Choices come from the profile service, so the app never hard-codes them. */
export function AnswersForm({
  initial,
  submitLabel,
  onSubmit,
  saving,
  error,
  extra,
  blocked,
}: {
  initial?: Answers | null;
  submitLabel: string;
  onSubmit: (answers: Answers) => void;
  saving?: boolean;
  error?: string | null;
  extra?: React.ReactNode;
  /** Keeps the button off, e.g. until the health disclaimer is accepted. */
  blocked?: boolean;
}) {
  const { t } = useTranslation();
  const options = useOptions();
  const [draft, setDraft] = useState<Draft>(
    initial ?? { diet: "none", allergies: [], days_per_week: 3, injuries: "" },
  );
  if (!options.data) return <Loading />;
  const choices = options.data.choices;
  const [minDays, maxDays] = options.data.days_per_week;
  const set = (patch: Draft) => setDraft((current) => ({ ...current, ...patch }));
  const complete = SINGLE.every((field) => draft[field]) && draft.days_per_week;
  const days = draft.days_per_week ?? 3;

  return (
    <View className="gap-6">
      {SINGLE.map((field) => (
        <Choices
          key={field}
          label={t(field === "goal" ? "onboarding.goal" : `onboarding.${field}`)}
          options={choices[field] ?? []}
          value={draft[field]}
          onChange={(value) => set({ [field]: value } as Draft)}
          labelFor={(value) => t(`choices.${field}.${value}`)}
        />
      ))}

      <View className="gap-2">
        <Text className="font-inter-semibold text-[15px] text-forest">{t("onboarding.days")}</Text>
        <View className="flex-row items-center gap-4">
          <Stepper icon={<Minus size={18} color={colors.forest} />} disabled={days <= minDays} onPress={() => set({ days_per_week: days - 1 })} />
          <Text className="w-8 text-center font-inter-bold text-2xl text-forest">{days}</Text>
          <Stepper icon={<Plus size={18} color={colors.forest} />} disabled={days >= maxDays} onPress={() => set({ days_per_week: days + 1 })} />
        </View>
      </View>

      <View className="gap-2">
        <Text className="font-inter-semibold text-[15px] text-forest">{t("onboarding.allergies")}</Text>
        <View className="flex-row flex-wrap gap-2">
          {options.data.allergies.map((allergy) => {
            const list = draft.allergies ?? [];
            const selected = list.includes(allergy as never);
            return (
              <Chip
                key={allergy}
                label={t(`choices.allergies.${allergy}`)}
                selected={selected}
                onPress={() =>
                  set({ allergies: (selected ? list.filter((a) => a !== allergy) : [...list, allergy]) as Answers["allergies"] })
                }
              />
            );
          })}
        </View>
      </View>

      <Field
        label={t("onboarding.injuries")}
        placeholder={t("onboarding.injuriesPlaceholder")}
        value={draft.injuries === "none" ? "" : (draft.injuries ?? "")}
        onChangeText={(injuries) => set({ injuries })}
        multiline
        maxLength={200}
      />

      {extra}
      {error ? <Notice tone="danger">{error}</Notice> : null}
      <Button
        title={submitLabel}
        loading={saving}
        disabled={!complete || blocked}
        onPress={() => onSubmit({ ...draft, injuries: draft.injuries?.trim() || "none" } as Answers)}
      />
    </View>
  );
}

function Stepper({ icon, onPress, disabled }: { icon: React.ReactNode; onPress: () => void; disabled: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={disabled}
      className={`h-11 w-11 items-center justify-center rounded-full bg-sage ${disabled ? "opacity-40" : ""}`}
    >
      {icon}
    </Pressable>
  );
}
