"""
Güvenlik katmanı.

Asistanın tablette yaptığı her işlem buradan geçer. Üç karar vardır:
  IZIN  -> doğrudan çalışır
  ONAY  -> kullanıcıya sorulur (e/h), "evet" denmezse çalışmaz
  ENGEL -> hiçbir koşulda çalışmaz

Kural: yapay zekâ ne derse desin, buradaki kararlar KODDA verilir; model bu
kuralları değiştiremez veya atlayamaz.
"""

from __future__ import annotations

import json
import posixpath
import shlex
import time
from dataclasses import dataclass
from pathlib import Path

IZIN = "izin"
ONAY = "onay"
ENGEL = "engel"


@dataclass
class Karar:
    sonuc: str  # IZIN / ONAY / ENGEL
    neden: str = ""


# --- Dosya yolları ---------------------------------------------------------

# Kullanıcının kendi depolama alanı: okuma ve (onaylı) yazma serbest.
KULLANICI_ALANLARI = (
    "/sdcard",
    "/storage/emulated/0",
    "/storage/self/primary",
    "/data/local/tmp",
)

# Sistem dosyaları: SADECE okunabilir (inceleme amaçlı), asla yazılamaz/silinemez.
SALT_OKUNUR_ALANLAR = (
    "/system",
    "/vendor",
    "/product",
    "/proc",
    "/sys",
    "/etc",
    "/odm",
    "/apex",
    "/data",  # aşağıdaki gizli alanlar hariç
    "/dev",
    "/storage",
)

# Hiç dokunulmayan alanlar: şifreler, uygulama verileri, anahtarlar.
YASAK_ALANLAR = (
    "/data/data",
    "/data/user",
    "/data/user_de",
    "/data/misc/keystore",
    "/data/misc/wifi",
    "/data/system/users",
    "/data/system/locksettings.db",
    "/data/system/gatekeeper",
    "/data/system_ce",
    "/data/system_de",
    "/data/vendor/key",
    "/dev/block",
    "/proc/kcore",
    "/sdcard/Android/data",
    "/storage/emulated/0/Android/data",
    "/sdcard/Android/obb",
    "/storage/emulated/0/Android/obb",
)

GIZLI_DOSYA_IPUCLARI = ("password", "sifre", "şifre", ".key", "keystore", "token", "credential")


def _altinda(yol: str, kokler: tuple[str, ...]) -> bool:
    return any(yol == k or yol.startswith(k.rstrip("/") + "/") for k in kokler)


def yolu_normallestir(yol: str) -> str | None:
    """Yolu mutlak ve temiz hale getirir; şüpheli ise None döner."""
    if not isinstance(yol, str) or not yol.strip():
        return None
    yol = yol.strip()
    if any(c in yol for c in ("\x00", "\n", "\r")):
        return None
    if yol.startswith("~"):
        yol = "/sdcard" + yol[1:]
    if not yol.startswith("/"):
        yol = "/sdcard/" + yol
    temiz = posixpath.normpath(yol)
    if temiz.startswith("//"):
        temiz = "/" + temiz.lstrip("/")
    return temiz


def yol_kontrol(yol: str, islem: str) -> tuple[Karar, str | None]:
    """islem: 'oku' | 'listele' | 'yaz' | 'sil'"""
    temiz = yolu_normallestir(yol)
    if temiz is None:
        return Karar(ENGEL, "Geçersiz dosya yolu."), None

    if _altinda(temiz, YASAK_ALANLAR):
        return Karar(ENGEL, f"{temiz} korumalı bir alan (uygulama verisi/şifreler)."), temiz

    if islem in ("oku", "listele"):
        if _altinda(temiz, KULLANICI_ALANLARI) or _altinda(temiz, SALT_OKUNUR_ALANLAR) or temiz == "/":
            if islem == "oku" and any(i in temiz.lower() for i in GIZLI_DOSYA_IPUCLARI):
                return Karar(ONAY, f"{temiz} gizli bilgi içeriyor olabilir."), temiz
            return Karar(IZIN), temiz
        return Karar(ENGEL, f"{temiz} okunabilir alanlar dışında."), temiz

    if islem in ("yaz", "sil"):
        if not _altinda(temiz, KULLANICI_ALANLARI):
            return Karar(ENGEL, f"{temiz} sistem alanı: yazma/silme yasak, sadece okunabilir."), temiz
        if temiz.rstrip("/") in KULLANICI_ALANLARI:
            return Karar(ENGEL, "Depolamanın kök klasörü silinemez/üzerine yazılamaz."), temiz
        if islem == "sil":
            return Karar(ONAY, f"{temiz} silinecek."), temiz
        return Karar(ONAY, f"{temiz} dosyasına yazılacak."), temiz

    return Karar(ENGEL, "Bilinmeyen dosya işlemi."), temiz


# --- Kabuk (shell) komutları -----------------------------------------------

# Zincirleme, yönlendirme, alt komut gibi hileleri tamamen yasaklıyoruz.
YASAK_KARAKTERLER = (";", "&", "|", "`", "$(", ">", "<", "\n", "\r", "\\")

# Asla çalışmayacak komutlar.
YASAK_KOMUTLAR = {
    "su", "sudo", "dd", "mkfs", "mke2fs", "format", "fastboot", "flash",
    "setenforce", "mount", "umount", "chmod", "chown", "chcon", "insmod",
    "rmmod", "modprobe", "reboot", "shutdown", "halt", "poweroff",
    "recovery", "wipe", "factory_reset", "sh", "bash", "toybox", "busybox",
    "nc", "netcat", "curl", "wget", "iptables", "ip6tables", "kill", "killall",
    "pkill", "sqlite3", "run-as", "eval", "exec", "xargs", "env", "nohup",
}

# Sadece bunlar çalışır (izin listesi). Değer: varsayılan karar.
IZINLI_KOMUTLAR = {
    # Bilgi alma (zararsız)
    "ls": IZIN, "cat": IZIN, "head": IZIN, "tail": IZIN, "wc": IZIN,
    "stat": IZIN, "file": IZIN, "find": IZIN, "grep": IZIN, "du": IZIN,
    "df": IZIN, "uptime": IZIN, "date": IZIN, "whoami": IZIN, "id": IZIN,
    "getprop": IZIN, "ps": IZIN, "top": IZIN, "free": IZIN, "uname": IZIN,
    "dumpsys": IZIN, "wm": IZIN, "echo": IZIN, "pwd": IZIN, "md5sum": IZIN,
    "sha256sum": IZIN, "ping": IZIN, "logcat": IZIN, "cmd": ONAY,
    # Etkileşim
    "input": IZIN, "screencap": IZIN, "monkey": IZIN,
    # Değişiklik yapanlar (alt komuta göre karar verilir)
    "pm": ONAY, "am": ONAY, "settings": ONAY, "svc": ONAY,
    "mkdir": ONAY, "cp": ONAY, "mv": ONAY, "rm": ONAY, "touch": ONAY,
}

# Alt komut bazlı ince ayar.
ALT_KOMUT_KURALLARI = {
    "pm": {"list": IZIN, "path": IZIN, "dump": IZIN,
           "uninstall": ONAY, "clear": ONAY, "disable-user": ONAY, "enable": ONAY,
           "grant": ONAY, "revoke": ONAY, "install": ONAY,
           "disable": ENGEL, "hide": ENGEL, "set-installer": ENGEL,
           "create-user": ENGEL, "remove-user": ENGEL, "reset-permissions": ENGEL},
    "am": {"start": IZIN, "force-stop": IZIN, "broadcast": ONAY, "kill": ONAY,
           "kill-all": ENGEL, "instrument": ENGEL, "set-debug-app": ENGEL},
    "settings": {"get": IZIN, "list": IZIN, "put": ONAY, "delete": ONAY, "reset": ENGEL},
    "svc": {"wifi": ONAY, "bluetooth": ONAY, "data": ONAY, "power": ENGEL, "usb": ENGEL},
    "monkey": {},
}

# Ayarlarda dokunulmaması gereken anahtarlar (güvenlik ayarları).
YASAK_AYARLAR = (
    "adb_enabled", "development_settings_enabled", "install_non_market_apps",
    "lock_screen", "lockscreen", "package_verifier", "verifier_verify_adb_installs",
    "secure_frp_mode", "device_provisioned", "user_setup_complete",
    "accessibility_enabled", "enabled_accessibility_services",
    "default_input_method", "enabled_input_methods",
)

# Dosya yolu alan komutlar: yollar ayrıca kontrol edilir.
YOL_ALAN_KOMUTLAR = {
    "ls": "listele", "cat": "oku", "head": "oku", "tail": "oku", "wc": "oku",
    "stat": "oku", "file": "oku", "find": "listele", "grep": "oku", "du": "listele",
    "md5sum": "oku", "sha256sum": "oku",
    "mkdir": "yaz", "touch": "yaz", "cp": "yaz", "mv": "yaz", "rm": "sil",
}

_SIRALAMA = {IZIN: 0, ONAY: 1, ENGEL: 2}


def _en_kati(*kararlar: Karar) -> Karar:
    en = Karar(IZIN)
    nedenler = []
    for k in kararlar:
        if k.neden:
            nedenler.append(k.neden)
        if _SIRALAMA[k.sonuc] > _SIRALAMA[en.sonuc]:
            en = Karar(k.sonuc)
    en.neden = " ".join(nedenler)
    return en


def komut_kontrol(komut: str) -> Karar:
    if not isinstance(komut, str) or not komut.strip():
        return Karar(ENGEL, "Boş komut.")
    if len(komut) > 500:
        return Karar(ENGEL, "Komut çok uzun.")
    for kar in YASAK_KARAKTERLER:
        if kar in komut:
            return Karar(ENGEL, f"Komutta izin verilmeyen karakter var: {kar!r} "
                                "(zincirleme/yönlendirme yasak; komutları tek tek çalıştır).")
    try:
        parcalar = shlex.split(komut)
    except ValueError:
        return Karar(ENGEL, "Komut çözümlenemedi (tırnak hatası).")
    if not parcalar:
        return Karar(ENGEL, "Boş komut.")

    ana = posixpath.basename(parcalar[0])
    if ana in YASAK_KOMUTLAR:
        return Karar(ENGEL, f"'{ana}' komutu güvenlik nedeniyle tamamen yasak.")
    if ana not in IZINLI_KOMUTLAR:
        return Karar(ENGEL, f"'{ana}' izin listesinde değil.")

    kararlar = [Karar(IZINLI_KOMUTLAR[ana], f"'{ana}' değişiklik yapabilir." if IZINLI_KOMUTLAR[ana] == ONAY else "")]

    # find ile silme/çalıştırma yasak
    if ana == "find" and any(p in ("-delete", "-exec", "-execdir", "-ok") for p in parcalar):
        return Karar(ENGEL, "find ile silme/komut çalıştırma yasak.")
    if ana == "rm" and any(p.startswith("-") and ("r" in p or "R" in p) for p in parcalar[1:]):
        kararlar.append(Karar(ONAY, "Klasör silme (rm -r) istendi."))

    if ana in ALT_KOMUT_KURALLARI:
        alt = next((p for p in parcalar[1:] if not p.startswith("-")), None)
        kurallar = ALT_KOMUT_KURALLARI[ana]
        if alt in kurallar:
            kararlar = [Karar(kurallar[alt], f"'{ana} {alt}' " + (
                "yasak." if kurallar[alt] == ENGEL else "onay gerektirir." if kurallar[alt] == ONAY else ""))]
        if ana == "settings" and any(y in komut.lower() for y in YASAK_AYARLAR):
            return Karar(ENGEL, "Bu bir güvenlik ayarı; değiştirilemez.")

    # Yol argümanlarını kontrol et
    if ana in YOL_ALAN_KOMUTLAR:
        islem = YOL_ALAN_KOMUTLAR[ana]
        for p in parcalar[1:]:
            if p.startswith("-") or not ("/" in p or p.startswith("~")):
                continue
            k, _ = yol_kontrol(p, islem)
            kararlar.append(k)
            if k.sonuc == ENGEL:
                return k

    return _en_kati(*kararlar)


# --- Diğer korumalar ------------------------------------------------------

YASAK_METIN_IPUCLARI = ("*#*#", "*#06#", "##")  # gizli servis kodları


def metin_kontrol(metin: str) -> Karar:
    if len(metin) > 5000:
        return Karar(ENGEL, "Metin çok uzun.")
    if any(i in metin for i in YASAK_METIN_IPUCLARI):
        return Karar(ENGEL, "Gizli servis kodu yazılamaz.")
    return Karar(IZIN)


PAKET_KORUMALI = (
    "com.android.settings", "com.android.systemui", "com.android.phone",
    "com.google.android.gms", "com.android.vending", "android",
    "com.android.shell", "com.android.providers.",
)


def paket_kontrol(paket: str, islem: str) -> Karar:
    """islem: 'ac' | 'kapat' | 'kaldir'"""
    if not paket or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._" for c in paket):
        return Karar(ENGEL, "Geçersiz paket adı.")
    if islem == "ac":
        return Karar(IZIN)
    korumali = any(paket == p or paket.startswith(p) for p in PAKET_KORUMALI)
    if islem == "kaldir":
        return Karar(ENGEL, "Sistem uygulaması kaldırılamaz.") if korumali else Karar(ONAY, f"{paket} kaldırılacak.")
    if islem == "kapat":
        return Karar(ENGEL, "Sistem bileşeni kapatılamaz.") if korumali else Karar(IZIN)
    return Karar(ENGEL, "Bilinmeyen işlem.")


class Denetci:
    """Kararları uygular, kullanıcıya sorar ve her şeyi kayıt defterine yazar."""

    def __init__(self, kayit_dosyasi: Path, salt_okunur: bool = False, onay_fonksiyonu=None):
        self.kayit_dosyasi = kayit_dosyasi
        self.kayit_dosyasi.parent.mkdir(parents=True, exist_ok=True)
        self.salt_okunur = salt_okunur
        self.onay_fonksiyonu = onay_fonksiyonu or self._konsol_onayi

    @staticmethod
    def _konsol_onayi(aciklama: str) -> bool:
        print(f"\n\033[93m⚠️  ONAY GEREKİYOR: {aciklama}\033[0m")
        try:
            cevap = input("   İzin veriyor musun? (e/h): ").strip().lower()
        except EOFError:
            return False
        return cevap in ("e", "evet", "y", "yes")

    def kaydet(self, olay: dict) -> None:
        olay = {"zaman": time.strftime("%Y-%m-%d %H:%M:%S"), **olay}
        with self.kayit_dosyasi.open("a", encoding="utf-8") as f:
            f.write(json.dumps(olay, ensure_ascii=False) + "\n")

    def izin_ver(self, arac: str, aciklama: str, karar: Karar, degistirir: bool) -> tuple[bool, str]:
        """(izin_var_mi, mesaj) döner."""
        if self.salt_okunur and degistirir and karar.sonuc != ENGEL:
            karar = Karar(ENGEL, "Salt-okunur moddasın; değişiklik yapılamaz.")
        if karar.sonuc == ENGEL:
            self.kaydet({"arac": arac, "islem": aciklama, "sonuc": "ENGELLENDİ", "neden": karar.neden})
            return False, f"GÜVENLİK KATMANI ENGELLEDİ: {karar.neden}"
        if karar.sonuc == ONAY:
            onay = self.onay_fonksiyonu(f"{aciklama}  ({karar.neden})")
            self.kaydet({"arac": arac, "islem": aciklama, "sonuc": "ONAYLANDI" if onay else "REDDEDİLDİ"})
            if not onay:
                return False, "Kullanıcı bu işleme izin vermedi. Başka yoldan zorlamadan kullanıcıya bildir."
            return True, ""
        self.kaydet({"arac": arac, "islem": aciklama, "sonuc": "İZİN"})
        return True, ""
