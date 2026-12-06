"""
Tabletle ADB (Android Debug Bridge) üzerinden konuşan katman.

Bu sınıf güvenlik kontrolü YAPMAZ; kontroller araclar.py içinde guvenlik.py ile
yapılır. Buraya sadece kontrolden geçmiş istekler gelir.
"""

from __future__ import annotations

import io
import shlex
import subprocess

from PIL import Image

EKRAN_MAKS_KENAR = 1280  # Claude'a gönderilen ekran görüntüsünün en uzun kenarı

TUSLAR = {
    "ana_ekran": "KEYCODE_HOME", "geri": "KEYCODE_BACK", "son_uygulamalar": "KEYCODE_APP_SWITCH",
    "ses_ac": "KEYCODE_VOLUME_UP", "ses_kis": "KEYCODE_VOLUME_DOWN", "sessiz": "KEYCODE_VOLUME_MUTE",
    "guc": "KEYCODE_POWER", "enter": "KEYCODE_ENTER", "sil": "KEYCODE_DEL",
    "oynat_duraklat": "KEYCODE_MEDIA_PLAY_PAUSE", "sonraki": "KEYCODE_MEDIA_NEXT",
    "onceki": "KEYCODE_MEDIA_PREVIOUS", "uyandir": "KEYCODE_WAKEUP", "uyut": "KEYCODE_SLEEP",
    "bildirimler": "KEYCODE_NOTIFICATION", "tab": "KEYCODE_TAB", "arama": "KEYCODE_SEARCH",
}


class TabletHatasi(Exception):
    pass


class Tablet:
    def __init__(self, cihaz: str | None = None, zaman_asimi: int = 30):
        self.cihaz = cihaz
        self.zaman_asimi = zaman_asimi
        self.olcek = 1.0  # ekran görüntüsü küçültme oranı (koordinat çevirisi için)

    # -- düşük seviye -------------------------------------------------------
    def _adb(self, *args: str, ikili: bool = False, girdi: bytes | None = None) -> bytes | str:
        komut = ["adb"] + (["-s", self.cihaz] if self.cihaz else []) + list(args)
        try:
            sonuc = subprocess.run(komut, capture_output=True, timeout=self.zaman_asimi, input=girdi)
        except FileNotFoundError:
            raise TabletHatasi("'adb' bulunamadı. Kurulum için README.md'ye bak.")
        except subprocess.TimeoutExpired:
            raise TabletHatasi("Tablet zamanında cevap vermedi.")
        if sonuc.returncode != 0:
            hata = (sonuc.stderr or sonuc.stdout).decode("utf-8", "replace").strip()
            raise TabletHatasi(hata or f"adb hata kodu {sonuc.returncode}")
        return sonuc.stdout if ikili else sonuc.stdout.decode("utf-8", "replace")

    def kabuk(self, komut: str) -> str:
        """Kontrolden geçmiş bir komutu tablette çalıştırır."""
        cikti = self._adb("shell", komut)
        return cikti[:20000] + ("\n...(kısaltıldı)" if len(cikti) > 20000 else "")

    def baglanti_kontrol(self) -> str:
        cikti = self._adb("devices")
        satirlar = [s for s in cikti.splitlines()[1:] if s.strip()]
        hazir = [s.split()[0] for s in satirlar if s.endswith("device")]
        if not hazir:
            raise TabletHatasi("Bağlı tablet yok. USB/Kablosuz hata ayıklamayı aç ve 'adb devices' ile kontrol et.")
        if self.cihaz is None:
            self.cihaz = hazir[0]
        model = self.kabuk("getprop ro.product.model").strip()
        surum = self.kabuk("getprop ro.build.version.release").strip()
        return f"{model} (Android {surum}, {self.cihaz})"

    # -- ekran ---------------------------------------------------------------
    def ekran_goruntusu(self) -> tuple[bytes, int, int]:
        png = self._adb("exec-out", "screencap", "-p", ikili=True)
        resim = Image.open(io.BytesIO(png))
        g, y = resim.size
        self.olcek = max(g, y) / EKRAN_MAKS_KENAR if max(g, y) > EKRAN_MAKS_KENAR else 1.0
        if self.olcek != 1.0:
            resim = resim.resize((round(g / self.olcek), round(y / self.olcek)))
        tampon = io.BytesIO()
        resim.convert("RGB").save(tampon, format="JPEG", quality=80)
        return tampon.getvalue(), resim.size[0], resim.size[1]

    def _gercek(self, x: float, y: float) -> tuple[int, int]:
        return round(x * self.olcek), round(y * self.olcek)

    def dokun(self, x: float, y: float, uzun: bool = False) -> None:
        gx, gy = self._gercek(x, y)
        if uzun:
            self.kabuk(f"input swipe {gx} {gy} {gx} {gy} 800")
        else:
            self.kabuk(f"input tap {gx} {gy}")

    def kaydir(self, x1, y1, x2, y2, sure_ms: int = 300) -> None:
        a, b = self._gercek(x1, y1)
        c, d = self._gercek(x2, y2)
        self.kabuk(f"input swipe {a} {b} {c} {d} {int(sure_ms)}")

    def yazi_yaz(self, metin: str) -> None:
        # 'input text' boşluklarda sorun çıkarır; kelimeleri tek tek gönderip araya
        # boşluk tuşu basıyoruz. Not: Android'in 'input text' komutu Türkçe
        # karakterleri (ç, ğ, ı, ö, ş, ü) yazamayabilir; README'deki ADBKeyboard notuna bak.
        for i, kelime in enumerate(metin.split(" ")):
            if i:
                self.kabuk("input keyevent KEYCODE_SPACE")
            if kelime:
                self.kabuk("input text " + shlex.quote(kelime))

    def tus_bas(self, tus: str) -> None:
        if tus not in TUSLAR:
            raise TabletHatasi(f"Bilinmeyen tuş. Geçerli tuşlar: {', '.join(TUSLAR)}")
        self.kabuk(f"input keyevent {TUSLAR[tus]}")

    # -- uygulamalar -----------------------------------------------------------
    def uygulama_listesi(self, sadece_kullanici: bool = True) -> list[str]:
        cikti = self.kabuk("pm list packages" + (" -3" if sadece_kullanici else ""))
        return sorted(s.removeprefix("package:").strip() for s in cikti.splitlines() if s.strip())

    def uygulama_ac(self, paket: str) -> str:
        return self.kabuk(f"monkey -p {shlex.quote(paket)} -c android.intent.category.LAUNCHER 1")

    def uygulama_kapat(self, paket: str) -> None:
        self.kabuk(f"am force-stop {shlex.quote(paket)}")

    def uygulama_kaldir(self, paket: str) -> str:
        return self.kabuk(f"pm uninstall --user 0 {shlex.quote(paket)}")

    def baglanti_ac(self, url: str) -> str:
        return self.kabuk(f"am start -a android.intent.action.VIEW -d {shlex.quote(url)}")

    # -- dosyalar --------------------------------------------------------------
    def dosya_listele(self, yol: str) -> str:
        return self.kabuk(f"ls -la {shlex.quote(yol)}")

    def dosya_oku(self, yol: str, maks_bayt: int = 100_000) -> str:
        return self.kabuk(f"head -c {int(maks_bayt)} {shlex.quote(yol)}")

    def dosya_yaz(self, yol: str, icerik: str) -> None:
        # İçeriği stdin ile gönderiyoruz; böylece içerik asla komut olarak yorumlanmaz.
        self._adb("shell", f"cat > {shlex.quote(yol)}", girdi=icerik.encode("utf-8"))

    def dosya_sil(self, yol: str) -> None:
        self.kabuk(f"rm -f {shlex.quote(yol)}")

    # -- sistem ----------------------------------------------------------------
    def sistem_bilgisi(self) -> str:
        parcalar = {
            "Model": "getprop ro.product.model",
            "Android": "getprop ro.build.version.release",
            "Pil": "dumpsys battery",
            "Depolama": "df -h /data",
            "Bellek": "cat /proc/meminfo",
            "Çalışma süresi": "uptime",
            "Ekran": "wm size",
        }
        sonuc = []
        for ad, komut in parcalar.items():
            try:
                cikti = self.kabuk(komut).strip()
                if ad == "Pil":
                    cikti = "\n".join(s for s in cikti.splitlines() if any(
                        k in s for k in ("level", "status", "temperature", "AC powered", "USB powered")))
                if ad == "Bellek":
                    cikti = "\n".join(cikti.splitlines()[:3])
                sonuc.append(f"## {ad}\n{cikti}")
            except TabletHatasi as e:
                sonuc.append(f"## {ad}\n(alınamadı: {e})")
        return "\n\n".join(sonuc)

    def bildirimler(self) -> str:
        cikti = self.kabuk("dumpsys notification --noredact")
        satirlar = [s.strip() for s in cikti.splitlines()
                    if "android.title=" in s or "android.text=" in s or s.strip().startswith("pkg=")]
        return "\n".join(satirlar[:200]) or "Bildirim bulunamadı."
