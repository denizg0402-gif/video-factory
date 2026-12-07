#!/bin/bash
# Emülatörde Nova'yı kurar, açar, servisleri etkinleştirir; çökme olursa başarısız olur.
# Kullanım: duman-testi.sh <apk> <çıktı-klasörü>
APK="$1"; OUT="$2"; PKG=com.nova.asistan
mkdir -p "$OUT"
ekran() { adb shell screencap -p /sdcard/e.png && adb pull /sdcard/e.png "$OUT/$1.png" >/dev/null; \
          adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 && adb pull /sdcard/ui.xml "$OUT/$1.xml" >/dev/null; }
koordinat() { python3 - "$OUT/$1.xml" "$2" <<'PY'
import re, sys
x = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r'resource-id="' + re.escape(sys.argv[2]) + r'"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
print("%d %d" % ((int(m[1]) + int(m[3])) // 2, (int(m[2]) + int(m[4])) // 2) if m else "")
PY
}

adb shell getprop ro.build.version.release | tee "$OUT/android-surumu.txt"
adb install -r -g "$APK" || exit 1
adb logcat -c
adb shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n $PKG/.MainActivity
sleep 12
ekran 1-acilis
adb shell pidof $PKG > "$OUT/pid.txt" || echo "SÜREÇ YOK" > "$OUT/pid.txt"
adb shell dumpsys activity services $PKG > "$OUT/servisler.txt"

# Ekran kontrolü ve bildirim erişimini aç
adb shell settings put secure enabled_accessibility_services $PKG/$PKG.KontrolServisi
adb shell settings put secure accessibility_enabled 1
adb shell cmd notification allow_listener $PKG/$PKG.BildirimServisi
sleep 6
ekran 2-servisler-acik

# Bir mesaj yaz ve gönder (API anahtarı yokken anlaşılır bir uyarı vermeli)
adb shell am start -W -n $PKG/.MainActivity >/dev/null
sleep 3
ekran 3-uygulama
read GX GY <<< "$(koordinat 3-uygulama $PKG:id/girdi)"
if [ -n "$GX" ]; then
  adb shell input tap $GX $GY; sleep 1
  adb shell input text "merhaba"; sleep 1
  read SX SY <<< "$(koordinat 3-uygulama $PKG:id/gonderDugmesi)"
  adb shell input tap $SX $SY; sleep 5
fi
ekran 4-mesaj-gonderildi

# Okul modu: arka plana at, tekrar simgeden aç
adb shell input keyevent KEYCODE_HOME; sleep 2
adb shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n $PKG/.MainActivity >/dev/null
sleep 4
ekran 5-yeniden-acilis

adb logcat -d > "$OUT/logcat.txt"
adb logcat -d -b crash > "$OUT/crash.txt" 2>/dev/null
grep -n -A 40 -E "FATAL EXCEPTION|ANR in $PKG" "$OUT/logcat.txt" > "$OUT/hatalar.txt"
grep -n -E "Nova|nova\.asistan" "$OUT/logcat.txt" | tail -200 > "$OUT/nova-log.txt"
if [ -s "$OUT/hatalar.txt" ] || grep -q "$PKG" "$OUT/crash.txt" 2>/dev/null; then
  echo "❌ ÇÖKME BULUNDU:"; head -80 "$OUT/hatalar.txt"; cat "$OUT/crash.txt" | head -60; exit 1
fi
if grep -q "SÜREÇ YOK" "$OUT/pid.txt"; then echo "❌ Uygulama çalışmıyor"; exit 1; fi
grep -q "AsistanServisi" "$OUT/servisler.txt" || { echo "❌ AsistanServisi çalışmıyor"; exit 1; }
echo "✅ Duman testi geçti"
