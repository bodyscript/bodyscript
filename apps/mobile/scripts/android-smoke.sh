#!/usr/bin/env bash
# Installs the APK on a running emulator or phone, opens it, and checks the welcome screen, the sign-in page, and the
# address the browser returns to.
#   apps/mobile/scripts/android-smoke.sh <file.apk> <folder for screenshots>
set -euo pipefail
apk="${1:?usage: android-smoke.sh <file.apk> <output folder>}"
out="${2:?usage: android-smoke.sh <file.apk> <output folder>}"
app=app.bodyscript.mobile
mkdir -p "$out"

shot() { adb exec-out screencap -p > "$out/$1.png" || true; }
fail() {
  echo "$1" >&2
  shot failed
  adb logcat -d > "$out/logcat.txt" || true
  grep -A25 -E "FATAL EXCEPTION|Fatal signal|ReactNativeJS.*Error" "$out/logcat.txt" | tail -60 >&2 || true
  exit 1
}
# What is on screen as XML, or nothing while the screen is still changing.
screen() {
  adb shell uiautomator dump /sdcard/screen.xml >/dev/null 2>&1 || return 0
  adb exec-out cat /sdcard/screen.xml || return 0
}
# middle_of <xml> <text>: prints where the middle of this text is, or nothing.
middle_of() {
  grep -oE "(text|content-desc)=\"$2\"[^>]*bounds=\"\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]\"" <<<"$1" | head -1 |
    sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]"$/\1 \2 \3 \4/' | awk '{print int(($1+$3)/2), int(($2+$4)/2)}'
}
# wait_for <text> <seconds>: waits until the text is on screen and prints where its middle is.
wait_for() {
  local end=$((SECONDS + $2)) xml at
  while [ $SECONDS -lt $end ]; do
    xml=$(screen)
    # A slow emulator shows "System UI isn't responding" over the app; that says nothing about the app itself.
    if grep -q "System UI isn" <<<"$xml"; then
      # shellcheck disable=SC2046  # two numbers: x and y
      adb shell input tap $(middle_of "$xml" Wait) >/dev/null || true
      sleep 5
      continue
    fi
    at=$(middle_of "$xml" "$1" || true)
    if [ -n "$at" ]; then
      echo "$at"
      return 0
    fi
    sleep 3
  done
  return 1
}

adb shell settings put global hide_error_dialogs 1 || true
adb install -r "$apk"
adb logcat -c
# Skip Chrome's own first-start pages, so the sign-in page is what we see.
adb shell "echo 'chrome --disable-fre --no-first-run --no-default-browser-check' > /data/local/tmp/chrome-command-line" || true
adb shell am set-debug-app --persistent com.android.chrome || true

adb shell monkey -p "$app" -c android.intent.category.LAUNCHER 1 >/dev/null
at=$(wait_for "Sign in" 180) || fail "The welcome screen did not appear."
shot welcome
echo "Welcome screen: ok"

# shellcheck disable=SC2086  # two numbers: x and y
adb shell input tap $at
wait_for "Email[^\"]*" 120 >/dev/null || fail "The sign-in page did not open."
shot sign-in
echo "Sign-in page: ok"

# After sign-in the browser sends the phone to bodyscript://auth. The router must ignore it (src/app/+native-intent.ts).
# This made-up answer can't sign anyone in, so the welcome screen has to come back.
adb shell "am start -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d 'bodyscript://auth?state=test\&code=test' $app" >/dev/null
sleep 5
if grep -q "Unmatched Route" <<<"$(screen)"; then fail "The address after sign-in opened a page that does not exist."; fi
wait_for "Sign in" 60 >/dev/null || fail "The welcome screen did not come back after the sign-in address."
shot after-sign-in-address
echo "Address after sign-in: ok"
adb shell pidof "$app" >/dev/null || fail "The app stopped."
adb logcat -d > "$out/logcat.txt"
# Android names the app on the line after "FATAL EXCEPTION".
if grep -qE "Process: $app|Fatal signal.*bodyscript" "$out/logcat.txt"; then fail "The app crashed."; fi
echo "The app is still running: ok"
