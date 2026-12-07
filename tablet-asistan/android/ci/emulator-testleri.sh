#!/bin/bash
# Emülatörde: (1) cihaz içi testler (gradle), (2) uçtan uca duman testi.
APK="$1"; OUT="$2"
mkdir -p "$OUT"
DURUM=0
if [ -d tablet-asistan/android/app/src/androidTest ]; then
  (cd tablet-asistan/android && chmod +x gradlew && ./gradlew connectedDebugAndroidTest --no-daemon) 2>&1 | tail -120 | tee "$OUT/cihaz-testleri.txt"
  [ "${PIPESTATUS[0]}" -eq 0 ] || DURUM=1
  adb uninstall com.nova.asistan >/dev/null 2>&1
  adb uninstall com.nova.asistan.test >/dev/null 2>&1
fi
bash tablet-asistan/android/ci/duman-testi.sh "$APK" "$OUT" || DURUM=1
exit $DURUM
