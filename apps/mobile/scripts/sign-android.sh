#!/usr/bin/env bash
# Signs the APK from the Android workflow with our own key, so phones accept it and its later updates.
#   apps/mobile/scripts/sign-android.sh <test.apk> <signed.apk>
# The first run creates the key. Keep the key file and its password: without them nobody can update the app.
# keytool and apksigner ask for the password themselves; it is never an argument or stored.
set -euo pipefail
input="${1:?usage: sign-android.sh <test.apk> <signed.apk>}"
output="${2:?usage: sign-android.sh <test.apk> <signed.apk>}"
key="${BODYSCRIPT_ANDROID_KEY:-$HOME/.bodyscript/android-release.keystore}"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
apksigner=$(find "$sdk/build-tools" -name apksigner -type f 2>/dev/null | sort -V | tail -1)
[ -n "$apksigner" ] || { echo "apksigner not found. Install the Android SDK build tools." >&2; exit 1; }
[ -f "$input" ] || { echo "$input does not exist." >&2; exit 1; }

if [ ! -f "$key" ]; then
  echo "Creating the signing key. Choose a password (at least 6 characters) and save it in your password manager."
  mkdir -p "$(dirname "$key")" && chmod 700 "$(dirname "$key")"
  keytool -genkeypair -keystore "$key" -storetype PKCS12 -alias bodyscript -keyalg RSA -keysize 4096 \
    -validity 10000 -dname "CN=BodyScript"
  chmod 600 "$key"
fi

echo "Signing. Type the password of the key."
"$apksigner" sign --ks "$key" --ks-key-alias bodyscript --v4-signing-enabled false --out "$output" "$input"
"$apksigner" verify --print-certs "$output" | grep -E "DN|SHA-256"
echo "Signed: $output"
