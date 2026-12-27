/**
 * Phone notifications through Firebase Cloud Messaging (D24). The notification service writes the text; this file
 * asks for permission, tells the service which phone to reach, and opens the scan a notification is about.
 */
import {
  AuthorizationStatus,
  deleteToken,
  getInitialNotification,
  getMessaging,
  getToken,
  hasPermission,
  onMessage,
  onNotificationOpenedApp,
  onTokenRefresh,
  type RemoteMessage,
  requestPermission,
} from "@react-native-firebase/messaging";
import { router } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { AppState, Linking, PermissionsAndroid, Platform } from "react-native";

import { api, queryClient } from "./api";
import { keys } from "./queries";

async function allowed(): Promise<boolean> {
  if (Platform.OS === "android") {
    // only Android 13 and later ask; before that, notifications are allowed from the start
    if (Number(Platform.Version) < 33) return true;
    return PermissionsAndroid.check(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS!);
  }
  const status = await hasPermission(getMessaging());
  return status === AuthorizationStatus.AUTHORIZED || status === AuthorizationStatus.PROVISIONAL;
}

async function register(token?: string) {
  token ??= await getToken(getMessaging());
  await api.notification.PUT("/v1/notifications/devices", {
    body: { token, platform: Platform.OS === "ios" ? "ios" : "android" },
  });
}

/**
 * Ask once there is something to wait for (a sheet was just sent). The system shows its question only once;
 * `blocked` means it was refused earlier, so only the phone's settings can turn notifications on.
 */
export async function askForNotifications(): Promise<{ blocked: boolean }> {
  let blocked = false;
  try {
    if (Platform.OS === "android") {
      if (Number(Platform.Version) >= 33) {
        const answer = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS!);
        blocked = answer === PermissionsAndroid.RESULTS.NEVER_ASK_AGAIN;
      }
    } else {
      blocked = (await hasPermission(getMessaging())) === AuthorizationStatus.DENIED;
      if (!blocked) await requestPermission(getMessaging());
    }
    if (await allowed()) await register();
  } catch (error) {
    console.warn("notifications are not available:", error); // the inbox still works
  }
  return { blocked };
}

/** Whether this phone shows our notifications (null while checking), and the way to change it. */
export function useNotificationSetting() {
  const [on, setOn] = useState<boolean | null>(null);

  const check = useCallback(async () => {
    const yes = await allowed().catch(() => false);
    setOn(yes);
    return yes;
  }, []);

  useEffect(() => {
    void check();
    const listener = AppState.addEventListener("change", (state) => {
      if (state !== "active") return;
      // back from the phone's settings: notifications may have just been turned on
      void check().then((yes) => (yes ? register().catch(() => undefined) : undefined));
    });
    return () => listener.remove();
  }, [check]);

  const change = useCallback(async () => {
    if (await check()) return Linking.openSettings(); // only the phone's settings can turn them off
    const { blocked } = await askForNotifications();
    if (blocked) return Linking.openSettings();
    await check();
  }, [check]);

  return { on, change };
}

function openScan(message: RemoteMessage | null) {
  const scanId = message?.data?.scan_id;
  if (typeof scanId === "string" && scanId) router.push(`/scan/${scanId}`);
}

/** Runs once the saved sign-in is restored. `ready`: signed in and past onboarding, so scans can be opened. */
export function useNotifications(signedIn: boolean, ready: boolean) {
  useEffect(() => {
    // Without its token this phone stops getting the previous user's notifications, even if the sign-out was
    // automatic. The service forgets the token the next time it tries to use it.
    if (!signedIn) deleteToken(getMessaging()).catch(() => undefined);
  }, [signedIn]);

  useEffect(() => {
    if (!ready) return;
    const messaging = getMessaging();
    void allowed()
      .then((yes) => (yes ? register() : undefined))
      .catch((error) => console.warn("this phone was not registered for notifications:", error));
    void getInitialNotification(messaging).then(openScan);
    const stop = [
      onTokenRefresh(messaging, (token) => void register(token).catch(() => undefined)),
      onNotificationOpenedApp(messaging, openScan),
      onMessage(messaging, () => {
        void queryClient.invalidateQueries({ queryKey: keys.inbox });
        void queryClient.invalidateQueries({ queryKey: keys.scans });
      }),
    ];
    return () => stop.forEach((unsubscribe) => unsubscribe());
  }, [ready]);
}
