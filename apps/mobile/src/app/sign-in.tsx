import * as AuthSession from "expo-auth-session";
import { Check } from "lucide-react-native";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors } from "@bodyscript/brand";
import { LogoBadge } from "@/components/logo-badge";
import { Body, Button, Chip, Notice } from "@/components/ui";
import { redirectUri, scopes, useAuth } from "@/lib/auth";
import { config } from "@/lib/config";
import i18n from "@/lib/i18n";

export default function SignIn() {
  const { t } = useTranslation();
  const discovery = AuthSession.useAutoDiscovery(config.authIssuer);
  const base = { clientId: config.authClientId, redirectUri, scopes, usePKCE: true };
  // kc_locale makes Keycloak's pages follow the app's language; ui_locales alone loses to the language cookie
  // left by an earlier visit, so the sign-up page could open in English while the app was in Turkish.
  const locale = { ui_locales: i18n.language, kc_locale: i18n.language };
  const [signInRequest, , promptSignIn] = AuthSession.useAuthRequest(
    { ...base, extraParams: locale },
    discovery,
  );
  const [createRequest, , promptCreate] = AuthSession.useAuthRequest(
    { ...base, extraParams: { ...locale, prompt: "create" } },
    discovery,
  );
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function start(create: boolean) {
    const request = create ? createRequest : signInRequest;
    const prompt = create ? promptCreate : promptSignIn;
    if (!request || !discovery) return;
    setBusy(true);
    setFailed(false);
    try {
      // an ephemeral browser session, so signing out really signs out
      const result = await prompt({ preferEphemeralSession: true });
      if (result.type !== "success") {
        if (result.type === "error") setFailed(true);
        return;
      }
      const tokens = await AuthSession.exchangeCodeAsync(
        {
          clientId: config.authClientId,
          code: result.params.code!,
          redirectUri,
          extraParams: { code_verifier: request.codeVerifier! },
        },
        discovery,
      );
      await useAuth.getState().signedIn(tokens);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const points = t("signIn.points", { returnObjects: true }) as string[];
  return (
    <SafeAreaView className="flex-1 bg-forest">
      <View className="flex-row justify-end gap-2 px-5 pt-2">
        {(["en", "tr"] as const).map((language) => (
          <Chip
            key={language}
            label={language.toUpperCase()}
            selected={i18n.language === language}
            onPress={() => void i18n.changeLanguage(language)}
          />
        ))}
      </View>
      <View className="flex-1 justify-center gap-6 px-6">
        <LogoBadge size={64} />
        <View className="gap-3">
          <Text className="font-inter-bold text-[40px] leading-[46px] text-cream">BodyScript</Text>
          <Text className="font-inter-medium text-lg leading-7 text-lime">{t("signIn.tagline")}</Text>
        </View>
        <View className="gap-3">
          {points.map((point) => (
            <View key={point} className="flex-row items-start gap-3">
              <View className="mt-0.5 rounded-full bg-green p-1">
                <Check size={14} color={colors.white} strokeWidth={3} />
              </View>
              <Body className="flex-1 text-sage">{point}</Body>
            </View>
          ))}
        </View>
      </View>
      <View className="gap-3 px-6 pb-6">
        {failed && <Notice tone="danger">{t("signIn.failed")}</Notice>}
        <Button title={t("signIn.signIn")} onPress={() => void start(false)} loading={busy} disabled={!discovery} />
        <Button title={t("signIn.createAccount")} variant="secondary" onPress={() => void start(true)} disabled={busy || !discovery} />
      </View>
    </SafeAreaView>
  );
}
