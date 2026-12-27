import { colors } from "@bodyscript/brand";
import { router } from "expo-router";
import { Bell, Calculator, Info, LifeBuoy, ShieldCheck, Sparkles, Trash2 } from "lucide-react-native";
import { useTranslation } from "react-i18next";
import * as WebBrowser from "expo-web-browser";
import { ActivityIndicator, Alert, View } from "react-native";

import { BackLink, Button, Caption, Card, Choices, Notice, Row, Screen, Title } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { links } from "@/lib/config";
import i18n, { type Language } from "@/lib/i18n";
import { useNotificationSetting } from "@/lib/push";
import { useDeleteAccount, useProfile, useSaveProfile } from "@/lib/queries";

export default function Settings() {
  const { t } = useTranslation();
  const profile = useProfile();
  const save = useSaveProfile();
  const notifications = useNotificationSetting();
  const language = (profile.data?.language ?? i18n.language) as Language;

  const changeLanguage = (value: Language) => {
    void i18n.changeLanguage(value);
    // notifications use the saved language, so go back to it when the new one couldn't be saved
    save.mutate({ language: value }, { onError: () => void i18n.changeLanguage(language) });
  };

  const remove = useDeleteAccount();

  const confirmDelete = () =>
    Alert.alert(t("settings.deleteAccountTitle"), t("settings.deleteAccountHint"), [
      { text: t("common.cancel"), style: "cancel" },
      { text: t("settings.deleteAccount"), style: "destructive", onPress: () => remove.mutate() },
    ]);

  return (
    <Screen>
      <BackLink />
      <Title>{t("settings.title")}</Title>

      <Card>
        <Choices
          label={t("settings.language")}
          options={["en", "tr"] as const}
          value={language}
          onChange={changeLanguage}
          labelFor={(value) => t(`choices.language.${value}`)}
        />
        <Caption>{t("settings.languageHint")}</Caption>
        {save.isError ? <Notice tone="danger">{t("common.somethingWrong")}</Notice> : null}
      </Card>

      <Card className="py-1">
        <Row
          icon={<Bell color={colors.green} size={20} />}
          label={t("settings.notifications")}
          value={notifications.on === null ? undefined : t(notifications.on ? "settings.on" : "settings.off")}
          onPress={() => void notifications.change()}
        />
        <View className="-mx-4 -my-3 h-px bg-line" />
        <Row
          icon={<Sparkles color={colors.green} size={20} />}
          label={t("ai.setting")}
          value={profile.data ? (profile.data.ai_consent_at ? t("settings.on") : t("settings.off")) : undefined}
          onPress={() => router.push("/ai")}
        />
        <View className="-mx-4 -my-3 h-px bg-line" />
        <Row
          icon={<Calculator color={colors.green} size={20} />}
          label={t("method.title")}
          onPress={() => router.push("/method")}
        />
      </Card>

      <Card className="py-1">
        <Row
          icon={<ShieldCheck color={colors.green} size={20} />}
          label={t("settings.privacy")}
          onPress={() => void WebBrowser.openBrowserAsync(links.privacy)}
        />
        <View className="-mx-4 -my-3 h-px bg-line" />
        <Row
          icon={<LifeBuoy color={colors.green} size={20} />}
          label={t("settings.support")}
          onPress={() => void WebBrowser.openBrowserAsync(links.support)}
        />
        <View className="-mx-4 -my-3 h-px bg-line" />
        <Row
          icon={<Info color={colors.green} size={20} />}
          label={t("settings.about")}
          onPress={() => router.push("/about")}
        />
        <View className="-mx-4 -my-3 h-px bg-line" />
        <Row
          icon={
            remove.isPending ? (
              <ActivityIndicator color={colors.danger} />
            ) : (
              <Trash2 color={colors.danger} size={20} />
            )
          }
          label={t("settings.deleteAccount")}
          onPress={() => (remove.isPending ? undefined : confirmDelete())}
        />
      </Card>
      {remove.isError ? <Notice tone="danger">{remove.error.message}</Notice> : null}

      <Button title={t("profile.signOut")} variant="danger" onPress={() => void useAuth.getState().signOut()} />
    </Screen>
  );
}
