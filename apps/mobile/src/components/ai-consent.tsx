import { useTranslation } from "react-i18next";
import { Text, View } from "react-native";

import { Body, Caption, TextLink } from "@/components/ui";
import { links } from "@/lib/config";

/** What we send to Google Gemini and why. Shown wherever the user allows or stops AI plans. */
export function AiConsentText() {
  const { t } = useTranslation();
  const items = t("ai.items", { returnObjects: true }) as string[];
  return (
    <View className="gap-3">
      <Body>{t("ai.what")}</Body>
      <View className="gap-2">
        {items.map((item) => (
          <View key={item} className="flex-row gap-2">
            <Text className="font-inter-bold text-[15px] leading-[22px] text-green">•</Text>
            <Body className="flex-1">{item}</Body>
          </View>
        ))}
      </View>
      <Caption>{t("ai.notSent")}</Caption>
      <TextLink label={t("settings.privacy")} url={links.privacy} />
    </View>
  );
}
