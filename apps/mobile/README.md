# BodyScript mobile app

iOS and Android app, React Native with Expo SDK 58 (D21). Screens use NativeWind (D34), data comes through the
typed `@bodyscript/api-client` (D35) with TanStack Query and Zustand (D36), and progress charts use Victory
Native XL on Skia (D37). All text is in English and Turkish (D3).

## Firebase files

The app needs `GoogleService-Info.plist` and `google-services.json` in this folder. They are not in the repository.
Create a free Firebase project, add an iOS and an Android app with the id `app.bodyscript.mobile`, and download both files.

## Run it on the iOS simulator

Needs Xcode, CocoaPods 1.16 or newer (`brew install cocoapods`) and the backend running
([infra/README.md](../../infra/README.md)).

```bash
pnpm install                     # from the repo root
cd apps/mobile
npx expo run:ios                 # first time: generates ios/, installs pods, builds, starts Metro
```

After the first build, `npx expo start --dev-client` is enough until a native library changes.

Sign in with the local demo account listed in [infra/README.md](../../infra/README.md).

## Android emulator

The emulator reaches your Mac as 10.0.2.2, but Keycloak issues tokens for `localhost`, so forward the ports
instead:

```bash
adb reverse tcp:8000 tcp:8000 && adb reverse tcp:8080 tcp:8080
npx expo run:android
```

## Where things are

| Path | What |
|---|---|
| `src/app/` | Screens (Expo Router). `_layout.tsx` sends you to sign-in, onboarding or the app |
| `src/lib/auth.ts` | Keycloak sign-in with PKCE; only the refresh token is stored, in the Keychain / Keystore |
| `src/lib/queries.ts` | Every server call the screens use |
| `src/locales/` | English and Turkish texts |
| `src/components/` | Shared pieces: buttons, cards, the plan view, the questionnaire |

`ios/` and `android/` are generated (`npx expo prebuild`) and not committed.

## When the backend API changes

```bash
uv run python scripts/export_openapi.py          # from the repo root
pnpm --filter @bodyscript/api-client generate
pnpm turbo run lint                              # the app fails to type-check where it no longer fits
```

## Builds that use the live server

`eas.json` has a `preview` profile (an installable Android APK, plus an internal iOS build) and a `production`
profile. Both point the app at `https://api.bodyscript.fit` and `https://auth.bodyscript.fit`. They build on Expo's
service and need an Expo account (and an Apple Developer account for iPhones):

```bash
npx eas-cli login
npx eas-cli build --platform android --profile preview
```

## The Android app people download

`https://bodyscript.fit/download/bodyscript.apk` is a signed APK on the server, outside Git. To replace it:

1. Raise `android.versionCode` in `app.json`. The Android workflow builds the APK and opens it on an emulator.
2. Download the `bodyscript-test-apk` artifact and sign it with our key. The first run creates the key in
   `~/.bodyscript/`. Back up that file and its password: phones refuse an update signed with any other key.

   ```bash
   apps/mobile/scripts/sign-android.sh app-release.apk bodyscript.apk
   ```

3. Copy it to the server under a temporary name, then rename it, so nobody downloads half a file:

   ```bash
   scp bodyscript.apk deploy@<server>:/opt/bodyscript/downloads/new.apk
   ssh deploy@<server> 'cd /opt/bodyscript/downloads && chmod 644 new.apk && mv new.apk bodyscript.apk'
   ```

To take the app offline, delete that file.
