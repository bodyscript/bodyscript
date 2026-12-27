import { colors } from "@bodyscript/brand";
import { router } from "expo-router";
import { Settings } from "lucide-react-native";
import { useTranslation } from "react-i18next";
import { View } from "react-native";

import { Body, Button, Caption, Card, Heading, Row, Screen, Title } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useProfile } from "@/lib/queries";

export default function ProfileTab() {
  const { t } = useTranslation();
  const user = useAuth((state) => state.user);
  const profile = useProfile();
  const answers = profile.data?.answers;

  return (
    <Screen>
      <Title>{t("profile.title")}</Title>
      <Card>
        <Heading>{user?.name ?? user?.email ?? ""}</Heading>
        {user?.email && user.name ? <Caption>{user.email}</Caption> : null}
      </Card>

      {answers && (
        <Card>
          <Heading>{t("profile.answers")}</Heading>
          <View className="gap-1">
            <Body>{t(`choices.goal.${answers.goal}`)} · {t(`choices.experience.${answers.experience}`)}</Body>
            <Body>{t(`choices.equipment.${answers.equipment}`)} · {t("onboarding.daysShort", { count: answers.days_per_week })}</Body>
            <Body>{t(`choices.activity.${answers.activity}`)} · {t(`choices.diet.${answers.diet}`)}</Body>
          </View>
          <Button title={t("profile.editAnswers")} variant="secondary" onPress={() => router.push("/answers")} />
        </Card>
      )}

      <Card className="py-1">
        <Row
          icon={<Settings color={colors.green} size={20} />}
          label={t("settings.title")}
          onPress={() => router.push("/settings")}
        />
      </Card>
      <Caption className="text-center">{t("profile.about")}</Caption>
    </Screen>
  );
}
