import Constants from "expo-constants";

type Extra = { apiUrl: string; authIssuer: string; authClientId: string };
const extra = Constants.expoConfig?.extra as Extra;

/**
 * Local defaults point at the Docker Compose stack on this Mac. The iOS simulator reaches it on localhost;
 * for the Android emulator run `adb reverse tcp:8000 tcp:8000 && adb reverse tcp:8080 tcp:8080`.
 */
export const config = {
  apiUrl: process.env.EXPO_PUBLIC_API_URL ?? extra.apiUrl,
  authIssuer: process.env.EXPO_PUBLIC_AUTH_ISSUER ?? extra.authIssuer,
  authClientId: extra.authClientId,
};

export const links = {
  privacy: "https://bodyscript.fit/privacy",
  support: "https://bodyscript.fit/support",
};
