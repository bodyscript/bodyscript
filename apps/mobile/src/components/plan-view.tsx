import type { Plan } from "@bodyscript/api-client";
import { colors } from "@bodyscript/brand";
import { Image } from "expo-image";
import { ChevronDown, ChevronUp } from "lucide-react-native";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, Text, View } from "react-native";

import { Body, Caption, Card, Heading } from "@/components/ui";
import { exerciseText } from "@/lib/exercises";

type Exercise = Plan["days"][number]["exercises"][number];

export function PlanView({ plan }: { plan: Plan }) {
  const { t } = useTranslation();
  const [openDay, setOpenDay] = useState<number | null>(plan.days[0]?.day ?? null);
  return (
    <View className="gap-4">
      <Heading>{t("plan.workouts")}</Heading>
      {plan.days.map((day) => {
        const open = openDay === day.day;
        return (
          <Card key={day.day} className="gap-0 p-0">
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: open }}
              onPress={() => setOpenDay(open ? null : day.day)}
              className="flex-row items-center gap-3 p-4"
            >
              <View className="h-10 w-10 items-center justify-center rounded-md bg-lime">
                <Text className="font-inter-bold text-forest">{day.day}</Text>
              </View>
              <View className="flex-1">
                <Text className="font-inter-semibold text-base text-forest">{t("plan.day", { day: day.day })}</Text>
                <Caption>{day.focus}</Caption>
              </View>
              {open ? <ChevronUp color={colors.muted} /> : <ChevronDown color={colors.muted} />}
            </Pressable>
            {open && (
              <View className="gap-1 border-t border-line px-4 pb-4 pt-2">
                {day.exercises.map((exercise, index) => (
                  <ExerciseRow key={`${exercise.name}-${index}`} exercise={exercise} />
                ))}
                {day.cardio ? (
                  <View className="mt-2 rounded-md bg-sage p-3">
                    <Text className="font-inter-semibold text-sm text-forest">{t("plan.cardio")}</Text>
                    <Caption>{day.cardio}</Caption>
                  </View>
                ) : null}
              </View>
            )}
          </Card>
        );
      })}

      <Heading>{t("plan.meals")}</Heading>
      <Card>
        {plan.meals.map((meal, index) => (
          <View key={`${meal.meal}-${index}`} className={`gap-1 ${index ? "border-t border-line pt-3" : ""}`}>
            <View className="flex-row justify-between">
              <Text className="font-inter-semibold text-[15px] text-forest">{meal.meal}</Text>
              <Caption>
                {meal.calories} kcal · {meal.protein_g} g {t("nutrition.protein").toLowerCase()}
              </Caption>
            </View>
            <Body>{meal.food}</Body>
          </View>
        ))}
      </Card>
      <Caption className="text-center">{t("plan.disclaimer")}</Caption>
    </View>
  );
}

function ExerciseRow({ exercise }: { exercise: Exercise }) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const { name, english, instructions } = exerciseText(exercise, i18n.language);
  const hasDetails = !!(instructions.length || exercise.images?.length);
  return (
    <View className="py-2">
      <Pressable
        accessibilityRole="button"
        disabled={!hasDetails}
        onPress={() => setOpen(!open)}
        className="flex-row items-center gap-3"
      >
        {exercise.images?.[0] ? (
          <Image source={exercise.images[0]} style={{ width: 52, height: 52, borderRadius: 10, backgroundColor: colors.sage }} contentFit="cover" transition={150} />
        ) : (
          <View className="h-[52px] w-[52px] rounded-[10px] bg-sage" />
        )}
        <View className="flex-1">
          <Text className="font-inter-medium text-[15px] text-ink">{name}</Text>
          <Caption>{t("plan.sets", { sets: exercise.sets, reps: exercise.reps })}</Caption>
        </View>
      </Pressable>
      {open && (
        <View className="mt-3 gap-3">
          <View className="flex-row gap-2">
            {exercise.images?.map((uri) => (
              <Image key={uri} source={uri} style={{ flex: 1, aspectRatio: 1.2, borderRadius: 12, backgroundColor: colors.sage }} contentFit="cover" />
            ))}
          </View>
          {english && english !== name ? <Caption>{t("plan.englishName", { name: english })}</Caption> : null}
          <Text className="font-inter-semibold text-sm text-forest">{t("plan.howTo")}</Text>
          {instructions.map((step, index) => (
            <Body key={index}>
              {index + 1}. {step}
            </Body>
          ))}
        </View>
      )}
    </View>
  );
}
