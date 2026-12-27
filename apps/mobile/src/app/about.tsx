import Constants from "expo-constants";
import { router } from "expo-router";
import { useTranslation } from "react-i18next";
import { Text, View } from "react-native";

import { LogoBadge } from "@/components/logo-badge";
import { Body, Button, Caption, Card, Heading, Screen, Title } from "@/components/ui";

const TEAM = ["Armin Khabazha", "Faraz Faiyazazar", "Armin Safizadeh"];

export default function About() {
  const { t } = useTranslation();
  return (
    <Screen sheet>
      <View className="flex-row items-center gap-4">
        <LogoBadge size={64} tone="dark" />
        <View className="flex-1">
          <Title>BodyScript</Title>
          <Caption>{t("about.version", { version: Constants.expoConfig?.version })}</Caption>
        </View>
      </View>
      <Body>{t("about.description")}</Body>

      <Card>
        <Heading>{t("about.team")}</Heading>
        <View className="gap-2">
          {TEAM.map((name) => (
            <Text key={name} className="font-inter-medium text-base text-ink">
              {name}
            </Text>
          ))}
        </View>
        <Caption>{t("about.project")}</Caption>
      </Card>
      <Caption>{t("about.inbody")}</Caption>

      <Caption>{t("profile.about")}</Caption>
      <Button title={t("common.close")} variant="secondary" onPress={() => router.back()} />
    </Screen>
  );
}
