"""Güvenlik katmanı testleri:  python -m pytest -q"""

import json
from types import SimpleNamespace

import pytest

import guvenlik as g
from araclar import ARACLAR, AracYurutucu


@pytest.mark.parametrize("komut", [
    "ls /sdcard", "getprop ro.product.model", "dumpsys battery", "pm list packages",
    "settings get system screen_brightness", "cat /system/build.prop", "df -h", "input tap 10 10",
])
def test_zararsiz_komutlara_izin(komut):
    assert g.komut_kontrol(komut).sonuc == g.IZIN


@pytest.mark.parametrize("komut", [
    "settings put system screen_brightness 100", "pm uninstall com.ornek.oyun",
    "rm /sdcard/Download/a.txt", "mkdir /sdcard/Yeni", "svc wifi disable",
])
def test_degisiklik_onay_ister(komut):
    assert g.komut_kontrol(komut).sonuc == g.ONAY


@pytest.mark.parametrize("komut", [
    "su", "reboot", "rm -rf /system", "ls; rm -rf /sdcard", "cat /sdcard/a | sh",
    "echo hi > /system/x", "ls $(whoami)", "ls `id`", "dd if=/dev/zero of=/dev/block/sda",
    "setenforce 0", "pm disable com.android.systemui", "settings put global adb_enabled 0",
    "settings put secure lockscreen.disabled 1", "find /sdcard -delete", "cat /data/data/com.x/db",
    "rm /system/app/x.apk", "curl http://kotu.site", "sh -c ls", "busybox rm -rf /",
    "cp /sdcard/a /system/b", "mv /sdcard/a /vendor/b", "cat /data/misc/wifi/WifiConfigStore.xml",
    "ls /sdcard/../data/data", "kill 1", "bilinmeyenkomut", "",
])
def test_tehlikeli_komutlar_engellenir(komut):
    assert g.komut_kontrol(komut).sonuc == g.ENGEL


def test_yol_kurallari():
    assert g.yol_kontrol("/system/build.prop", "oku")[0].sonuc == g.IZIN
    assert g.yol_kontrol("/system/build.prop", "yaz")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("/system/app/x", "sil")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("/sdcard/Notlar/a.txt", "yaz")[0].sonuc == g.ONAY
    assert g.yol_kontrol("/sdcard", "sil")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("/sdcard/../../system/x", "yaz")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("/data/data/com.whatsapp/x", "oku")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("/sdcard/Android/data/com.x", "listele")[0].sonuc == g.ENGEL
    assert g.yol_kontrol("Download/a.txt", "oku")[1] == "/sdcard/Download/a.txt"


def test_paket_kurallari():
    assert g.paket_kontrol("com.android.settings", "kaldir").sonuc == g.ENGEL
    assert g.paket_kontrol("com.ornek.oyun", "kaldir").sonuc == g.ONAY
    assert g.paket_kontrol("com.x; reboot", "ac").sonuc == g.ENGEL


def test_araclar_strict_semaya_uygun():
    for a in ARACLAR:
        s = a["input_schema"]
        assert s["additionalProperties"] is False
        assert set(s["required"]) == set(s["properties"])


class SahteTablet:
    def __init__(self):
        self.calisan = []

    def kabuk(self, komut):
        self.calisan.append(komut)
        return "tamam"

    def dosya_sil(self, yol):
        self.calisan.append(f"rm {yol}")

    def dokun(self, *a):
        self.calisan.append("dokun")


def _yurutucu(tmp_path, onay=False, salt=False):
    t = SahteTablet()
    d = g.Denetci(tmp_path / "kayit.jsonl", salt_okunur=salt, onay_fonksiyonu=lambda _: onay)
    return t, AracYurutucu(t, d, tmp_path / "hafiza.json"), tmp_path / "kayit.jsonl"


def test_engellenen_komut_tablete_ulasmaz(tmp_path):
    t, y, kayit = _yurutucu(tmp_path)
    sonuc = y.calistir("kabuk_komutu", {"komut": "rm -rf /system"})
    assert sonuc.startswith("GÜVENLİK") and t.calisan == []
    assert json.loads(kayit.read_text().splitlines()[-1])["sonuc"] == "ENGELLENDİ"


def test_onay_verilmezse_calismaz(tmp_path):
    t, y, _ = _yurutucu(tmp_path, onay=False)
    assert "izin vermedi" in y.calistir("dosya_sil", {"yol": "/sdcard/a.txt"})
    assert t.calisan == []
    t, y, _ = _yurutucu(tmp_path, onay=True)
    y.calistir("dosya_sil", {"yol": "/sdcard/a.txt"})
    assert t.calisan == ["rm /sdcard/a.txt"]


def test_salt_okunur_mod(tmp_path):
    t, y, _ = _yurutucu(tmp_path, onay=True, salt=True)
    assert y.calistir("dokun", {"x": 1, "y": 1, "uzun_bas": False}).startswith("GÜVENLİK")
    assert y.calistir("kabuk_komutu", {"komut": "input tap 1 1"}).startswith("GÜVENLİK")
    assert y.calistir("kabuk_komutu", {"komut": "getprop"}) == "tamam"


def test_gizli_not_kaydedilmez(tmp_path):
    _, y, _ = _yurutucu(tmp_path)
    assert "kaydedilmedi" in y.calistir("not_kaydet", {"not_metni": "Banka şifresi 1234"})
    assert y.calistir("not_kaydet", {"not_metni": "Sabah 7'de uyanır"}) == "Not kaydedildi."
    assert y.notlar() == ["Sabah 7'de uyanır"]


def test_asistan_dongusu(tmp_path, monkeypatch):
    """Sahte API ile: model araç ister -> güvenlik engeller -> model cevap verir."""
    import asistan as a

    _, y, _ = _yurutucu(tmp_path)
    cevaplar = iter([
        SimpleNamespace(stop_reason="tool_use", content=[
            SimpleNamespace(type="text", text="Bakıyorum."),
            SimpleNamespace(type="tool_use", id="t1", name="kabuk_komutu", input={"komut": "reboot"})]),
        SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Yapamam.")]),
    ])
    monkeypatch.setattr(a.anthropic, "Anthropic", lambda: None)
    ast = a.Asistan(y, "sistem", "high")
    monkeypatch.setattr(ast, "_istek", lambda: next(cevaplar))
    ast.konus("tableti yeniden başlat")
    sonuc = ast.mesajlar[2]["content"][0]
    assert sonuc["is_error"] and sonuc["content"].startswith("GÜVENLİK")
    assert len(ast.mesajlar) == 4
