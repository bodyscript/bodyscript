import "../global.css";

import { colors } from "@bodyscript/brand";
import {
  Inter_400Regular,
  Inter_500Medium,
  Inter_600SemiBold,
  Inter_700Bold,
  useFonts,
} from "@expo-google-fonts/inter";
import { QueryClientProvider } from "@tanstack/react-query";
import { Stack } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { LogBox, View } from "react-native";
import { GestureHandlerRootView } from "react-native-gesture-handler";

import { Body, Button, Caption, Title } from "@/components/ui";
import { queryClient } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import i18n from "@/lib/i18n";
import { useNotifications } from "@/lib/push";
import { useProfile } from "@/lib/queries";

// NativeWind 4 (react-native-css-interop 0.2.7, the latest stable) registers className support on every built-in
// component at startup, including ImageBackground, which React Native 0.88 deprecated and warns about when it is
// read. The app never uses ImageBackground, so this development-only warning says nothing about our code.
// Remove this line when NativeWind 5 is adopted.
LogBox.ignoreLogs(["ImageBackground is deprecated"]);

void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [fontsLoaded] = useFonts({ Inter_400Regular, Inter_500Medium, Inter_600SemiBold, Inter_700Bold });
  const authReady = useAuth((state) => state.ready);

  useEffect(() => {
    void useAuth.getState().restore();
  }, []);

  if (!fontsLoaded || !authReady) return null;
  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: colors.cream }}>
      <QueryClientProvider client={queryClient}>
        <StatusBar style="dark" />
        <Gate />
      </QueryClientProvider>
    </GestureHandlerRootView>
  );
}

/** Signed out → sign-in; signed in without answers → onboarding; otherwise the app. */
function Gate() {
  const { t } = useTranslation();
  const signedIn = useAuth((state) => state.session !== null);
  const profile = useProfile(signedIn);
  const waiting = signedIn && profile.isPending;
  const onboarded = profile.data?.onboarded ?? false;
  useNotifications(signedIn, signedIn && onboarded);

  useEffect(() => {
    if (!signedIn) queryClient.clear(); // never show the previous user's data
  }, [signedIn]);

  useEffect(() => {
    const language = profile.data?.language;
    if (language && language !== i18n.language) void i18n.changeLanguage(language);
  }, [profile.data?.language]);

  useEffect(() => {
    if (!waiting) void SplashScreen.hideAsync();
  }, [waiting]);

  useEffect(() => {
    if (profile.error) console.warn("profile failed to load:", profile.error);
  }, [profile.error]);

  if (waiting) return null;
  if (signedIn && profile.isError) {
    return (
      <View className="flex-1 justify-center gap-4 bg-cream px-6">
        <Title>BodyScript</Title>
        <Body>{t("common.somethingWrong")}</Body>
        {__DEV__ ? <Caption>{String(profile.error)}</Caption> : null}
        <Button title={t("common.retry")} onPress={() => void profile.refetch()} />
        <Button title={t("profile.signOut")} variant="ghost" onPress={() => void useAuth.getState().signOut()} />
      </View>
    );
  }

  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.cream } }}>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="sign-in" />
      </Stack.Protected>
      <Stack.Protected guard={signedIn && !onboarded}>
        <Stack.Screen name="onboarding" />
      </Stack.Protected>
      <Stack.Protected guard={signedIn && onboarded}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="scan/new" options={{ presentation: "modal" }} />
        <Stack.Screen name="scan/[id]" />
        <Stack.Screen name="answers" options={{ presentation: "modal" }} />
        <Stack.Screen name="inbox" />
        <Stack.Screen name="settings" />
        <Stack.Screen name="ai" />
        <Stack.Screen name="method" />
        <Stack.Screen name="about" options={{ presentation: "modal" }} />
      </Stack.Protected>
    </Stack>
  );
}
