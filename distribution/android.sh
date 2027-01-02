#!/bin/bash
set -euo pipefail
(cd android && gradle --no-daemon :app:testDebugUnitTest :app:assembleRelease)
bt="$ANDROID_HOME/build-tools/35.0.0"
test -x "$bt/apksigner"
ks="$RUNNER_TEMP/pocketbridge-alpha.p12"
trap 'rm -f "$ks"' EXIT
export PB_PASSWORD="$(openssl rand -hex 32)"
keytool -genkeypair -alias alpha -keystore "$ks" -storetype PKCS12 \
  -storepass:env PB_PASSWORD -keypass:env PB_PASSWORD -keyalg RSA -keysize 3072 \
  -validity 10000 -dname "CN=PocketBridge Alpha Test"
apk=packages/PocketBridge-0.5.2-alpha-android.apk
"$bt/zipalign" -f -p 4 android/app/build/outputs/apk/release/app-release-unsigned.apk "$RUNNER_TEMP/aligned.apk"
"$bt/apksigner" sign --ks "$ks" --ks-pass env:PB_PASSWORD --out "$apk" "$RUNNER_TEMP/aligned.apk"
"$bt/apksigner" verify --verbose --print-certs "$apk"
"$bt/aapt" dump badging "$apk" > "$RUNNER_TEMP/package.txt"
grep -F "package: name='ai.hassanraza.pocketbridge' versionCode='5' versionName='0.5.2-alpha'" "$RUNNER_TEMP/package.txt"
if grep -q 'application-debuggable' "$RUNNER_TEMP/package.txt"; then exit 1; fi
