# 📱 Tablet Asistanı

> **Yeni: Nova, tablete kurulan gerçek bir uygulama.** Kendi simgesi, sesli görüşme, ekran kontrolü,
> okul modu ve genişletilmiş güvenlik katmanı var. Kurulum için **[android/README.md](android/README.md)**.
> Aşağıdaki Python sürümü, tableti bilgisayardan ADB ile yönetmek isteyenler için duruyor.

Claude yapay zekâsıyla çalışan, **Android tabletini kontrol eden** kişisel asistan.
Türkçe konuşursun, o da tableti senin yerine kullanır.

**Örnekler:**
- "YouTube'u aç ve lofi müzik ara"
- "Pil durumu nasıl, depolamada ne kadar yer kaldı?"
- "İndirilenler klasöründe ne var? En büyük dosyalar hangileri?"
- "/system/build.prop dosyasını incele, bu tablet hakkında ne söylüyor?"
- "Bildirimlerimi özetle"
- "Yarın İstanbul'da hava nasıl olacak?" (web'de arar)
- "Ekran parlaklığını yarıya indir"
- "Sabahları kahve içtiğimi not al"

## 🛡️ Güvenlik katmanı

Asistan tabletin her yerine **bakabilir**, ama zarar veremez. Kurallar `guvenlik.py`
içindeki **kodda** uygulanır, yapay zekâ bunları değiştiremez veya atlayamaz:

| Ne | Karar |
|---|---|
| Ekran görme, dokunma, uygulama açma, bilgi okuma | ✅ Serbest |
| Sistem dosyalarını **okuma** (`/system`, `/proc`, `/vendor`...) | ✅ Serbest (sadece okuma) |
| Dosya yazma/silme (`/sdcard` içinde), uygulama kaldırma, ayar değiştirme, arama/SMS başlatma | ⚠️ **Senin onayını ister** (e/h) |
| Sistem alanlarına yazma/silme | ⛔ Yasak |
| Uygulama verileri, şifreler, Wi-Fi şifreleri, anahtar deposu (`/data/data`, keystore...) | ⛔ Okunamaz bile |
| `su`, `reboot`, `dd`, format, `setenforce`, `curl`... | ⛔ Yasak |
| Komut zincirleme (`;` `\|` `&&` `>` `$()`) ile hile | ⛔ Yasak |
| Ekran kilidi, geliştirici seçenekleri, erişilebilirlik gibi güvenlik ayarları | ⛔ Yasak |
| Sistem uygulamalarını kaldırma/kapatma | ⛔ Yasak |
| Şifre/kart bilgisini hafızaya kaydetme | ⛔ Yasak |

Ek korumalar:
- **İzin listesi:** Sadece tanınan komutlar çalışır; bilinmeyen her şey engellenir.
- **İşlem kaydı:** Her işlem `veri/islem_kaydi.jsonl` dosyasına yazılır (`/kayit` ile görürsün).
- **Sınır:** Tek bir istekte en fazla 50 işlem; sonsuz döngüye giremez.
- **Sahte talimat koruması:** Ekranda, dosyada veya web sayfasında "şunu yap" yazsa bile asistan
  bunu talimat saymaz, sadece senden emir alır.
- **Geri alınamaz işlemler:** Satın alma, mesaj gönderme, paylaşma gibi işlemlerden önce durup sorar.
- **Salt-okunur mod:** `python asistan.py --salt-oku` ile hiçbir şeyi değiştiremez, sadece bakar.

## ⚙️ Kurulum

İki seçenek var. **A** daha kolay; **B** bilgisayar gerektirmez.

### A) Bilgisayardan (USB ile)

1. **Tablette geliştirici seçeneklerini aç:** Ayarlar → Tablet hakkında → *Yapım numarası*na 7 kez dokun.
2. Ayarlar → Geliştirici seçenekleri → **USB hata ayıklama**'yı aç.
3. Bilgisayara **ADB** kur:
   - Windows: [Platform Tools](https://developer.android.com/tools/releases/platform-tools)'u indir, klasörü PATH'e ekle
   - Mac: `brew install android-platform-tools`
   - Linux: `sudo apt install adb`
4. Tableti USB ile bağla, tablette çıkan "USB hata ayıklamaya izin ver" sorusuna **İzin ver** de.
   `adb devices` komutu tableti göstermeli.
5. Python 3.10+ kurulu olsun, sonra bu klasörde:
   ```bash
   pip install -r requirements.txt
   ```

### B) Doğrudan tabletin üzerinde (Termux ile)

1. F-Droid'den **Termux**'u kur (Play Store sürümü eski).
2. Termux'ta:
   ```bash
   pkg install python android-tools git
   pip install anthropic pillow
   ```
3. Ayarlar → Geliştirici seçenekleri → **Kablosuz hata ayıklama**'yı aç → *Eşleme koduyla cihaz eşle*.
   Ekranı bölerek (Termux + Ayarlar yan yana) Termux'ta:
   ```bash
   adb pair localhost:EŞLEME_PORTU     # ekrandaki 6 haneli kodu gir
   adb connect localhost:BAĞLANTI_PORTU  # Kablosuz hata ayıklama ana ekranındaki port
   adb devices                          # cihaz görünmeli
   ```

### Claude'a bağlanma (her iki seçenek için)

Claude Console hesabıyla tarayıcıdan giriş yap (en kolayı):
```bash
ant auth login
```
ya da [console.anthropic.com](https://console.anthropic.com)'dan bir API anahtarı al:
```bash
export ANTHROPIC_API_KEY="sk-ant-..."      # Windows: setx ANTHROPIC_API_KEY "sk-ant-..."
```
> API kullanımı ücretlidir (kullandıkça öde). Ekran görüntüsü çok kullanan görevler daha fazla tutar.

## ▶️ Çalıştırma

```bash
python asistan.py              # normal
python asistan.py --salt-oku   # sadece bakar, hiçbir şeyi değiştirmez
python asistan.py --hizli      # daha hızlı, biraz daha az düşünür
python asistan.py --cihaz SERI # birden çok cihaz bağlıysa
```

Sohbet içi komutlar: `/yeni` (yeni sohbet), `/notlar` (asistanın senin hakkında hatırladıkları),
`/kayit` (son işlemler), `/cikis`. Çalışan bir işlemi **Ctrl+C** ile durdurabilirsin.

## 🔧 Özelleştirme

- **Kuralları değiştirmek:** `guvenlik.py` içindeki listeler (`IZINLI_KOMUTLAR`, `YASAK_ALANLAR`,
  `ALT_KOMUT_KURALLARI`...). Bir şeyi serbest bırakmadan önce iki kez düşün.
- **Asistanın kişiliği:** `asistan.py` içindeki `SISTEM_ISTEMI`.
- **Testler:** `python -m pytest -q` (güvenlik kurallarını kontrol eder; değişiklikten sonra çalıştır).

## ⚠️ Bilinen sınırlamalar

- Android'in yazı yazma komutu **Türkçe karakterleri** (ç, ğ, ı, ö, ş, ü) yazamayabilir. Çözüm:
  [ADBKeyboard](https://github.com/senzhk/ADBKeyBoard) kurup varsayılan klavye yapmak, ya da
  Türkçe karaktersiz yazdırmak.
- Bankacılık gibi bazı uygulamalar ekran görüntüsü alınmasını engeller (siyah ekran görünür).
- iPad desteklenmez; Apple tabletlerin dışarıdan kontrolüne izin vermiyor.
