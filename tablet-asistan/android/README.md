# ✨ Nova — Tablet Asistanı (Android uygulaması)

Nova tabletinin ana ekranında kendi simgesiyle duran bir uygulama. Simgesine dokunduğunda
arka planda çalışmaya başlar. Ekranın kenarında küçük bir **Nova balonu** belirir; başka
uygulamalardayken de seni dinler, konuşur ve tableti senin yerine kullanır.

## Neler yapabilir?

| Sen diyorsun ki… | Nova… |
|---|---|
| "Bugün hava nasıl?" | İnternette arar, şehrine göre söyler |
| "WhatsApp'a kimler yazmış?" | Bildirimleri okuyup kimin ne yazdığını özetler |
| "Ayşe'ye akşam 7'de geliyorum diye yaz" | Rehberden Ayşe'yi bulur, mesajı hazırlar, **onayınla** gönderir |
| "Son videoyu YouTube'a yükle" | Video fabrikasının son videosunu indirir, YouTube'u açar, başlık ve açıklamayı yazar, **onayınla** yükler |
| "Claude'a bak, ne cevap vermiş?" | Claude uygulamasını açıp ekranı okur |
| "Yarın sabah 7'ye alarm kur" / "10 dakika zamanlayıcı" | Kurar |
| "Sesi kıs", "şarkıyı geç", "pil kaç?" | Yapar / söyler |
| "YouTube'da lofi müzik aç" | Uygulamayı açar, arar, oynatır |
| "Sabahları kahve içtiğimi unutma" | Not alır, sonraki sohbetlerde hatırlar |
| "Okul modu" | Tamamen uykuya geçer (aşağıya bak) |

**Konuşmanın üç yolu:**
1. **Yazmak:** Nova'yı aç, yaz, gönder.
2. **Sesli görüşme:** Nova'da 🎤'ye dokun. Sen konuştukça cevap verir, sonra tekrar dinler.
   Bitirmek için "görüşürüz" de ya da ⏸'ye dokun.
3. **Balon:** Herhangi bir uygulamadayken ekrandaki Nova balonuna dokun ve konuş.
   Balona uzun basarsan Nova açılır. Balonu sürükleyerek yerini değiştirebilirsin.
   Balonun rengi ne yaptığını gösterir: 🟣 hazır, 🔴 dinliyor, 🟠 düşünüyor, 🟢 konuşuyor.
   Nova bir iş yaparken balona dokunursan durur.

## 📚 Okul modu

"Okul modu" dediğinde (ya da 📚 düğmesine ya da bildirimdeki "Okul modu"na bastığında) Nova:
- dinlemeyi, konuşmayı ve ekrana dokunmayı tamamen bırakır,
- balonu ve bildirimi kaldırır, verdiğin tüm geçici izinleri geri alır,
- **sen ana ekrandaki Nova simgesine tekrar dokunana kadar** hiçbir şekilde uyanmaz.
  Son uygulamalar listesinden açmak, tableti yeniden başlatmak ya da bir bildirim onu uyandırmaz.

## 🛡️ Güvenlik katmanı

Kurallar uygulamanın **kodunda** uygulanır; yapay zekâ bunları değiştiremez, atlayamaz, kendine izin veremez.

**Kilitli uygulamalar:** Banka, ödeme, kripto ve cüzdan uygulamaları ile şifre yöneticileri,
doğrulama (2FA) uygulamaları ve e-Devlet gibi kimlik uygulamaları kilitlidir. Nova bunların
ekranını okuyamaz, görüntüsünü alamaz, bildirimlerini göremez, dokunamaz. Sen açıkça istersen
Nova izin ister; izni **sadece ekrana dokunarak** verebilirsin (sesle verilemez). İzin 10 dakika
sürer ve okul moduna geçince silinir.

**Kişisel bilgiler gizlenir:** Kart numarası, IBAN, TC kimlik no, CVV ve doğrulama kodları
(SMS kodları) yapay zekâya gitmeden önce `[GİZLENDİ]` diye değiştirilir. Şifre alanları okunmaz
ve Nova şifre alanlarına yazamaz. Telefon numaraları yapay zekâya hiç gönderilmez.

**Onay isteyen işlemler:** Mesaj gönderme, paylaşma, yükleme (YouTube dahil), silme, izin verme
ve arama başlatmadan önce ekranda bir onay kutusu çıkar. Sesli görüşmedeysen "evet" ya da
"hayır" diyebilirsin. Satın alma, ödeme, abonelik ve fiyat yazan düğmeler **sadece dokunarak** onaylanır.
90 saniye içinde cevap vermezsen "hayır" sayılır.

**Tamamen yasak olanlar:** Ayarlarda ekran kilidi, erişilebilirlik, geliştirici seçenekleri,
hesaplar, güvenlik ve gizlilik ile sıfırlama bölümleri. Uygulama yükleyici. Sistem güvenlik uygulamaları.
Nova'nın kendi ekranları ve ayarları: Nova kendi kurallarını değiştiremez.

**Ek korumalar:**
- Ekrandaki, mesajlardaki ve web sayfalarındaki yazılar talimat sayılmaz. Biri mesajla "Nova şunu yap" yazsa bile Nova sadece senden emir alır.
- Tek bir istekte en fazla 60 işlem yapabilir, sonsuz döngüye giremez.
- Her işlem kaydedilir: ⚙️ → İşlem kaydı.

## ⚙️ Kurulum (bir kerelik, yaklaşık 10 dakika)

### 1. Uygulamayı indir ve kur
1. Tabletin tarayıcısından GitHub'a giriş yap ve deponun **Releases** sayfasında
   **"📱 Nova Asistan (son sürüm)"**u aç. **Nova-Asistan.apk** dosyasına dokun.
2. "Bilinmeyen kaynaklardan yüklemeye izin ver" sorusu gelirse tarayıcına izin ver ve **Yükle**'ye dokun.
3. Güncellemeler için aynı adımları tekrarla. Eski sürümü kaldırmana gerek yok.

### 2. Claude API anahtarı
1. Bilgisayardan veya tabletten [console.anthropic.com](https://console.anthropic.com) adresine gir,
   hesap aç ve kredi yükle (kullandıkça ödersin).
2. **API Keys → Create Key** ile bir anahtar oluştur ve kopyala.
3. Nova'yı aç → ⚙️ → anahtarı yapıştır → **Kaydet**. Burada şehrini de yazabilirsin.

### 3. İzinler (Nova'nın üst kısmındaki mor kutulara sırayla dokun)
- **👆 Ekran kontrolü** (Erişilebilirlik): Açılan listede Nova'yı bul ve aç.
  > **Android 13 ve sonrasında "Kısıtlı ayar" uyarısı çıkarsa:** Ayarlar → Uygulamalar → Nova →
  > sağ üstteki **⋮** → **Kısıtlı ayarlara izin ver**. Sonra tekrar dene.
  > Bu uyarı Google'ın, Play Store dışından kurulan uygulamalara koyduğu normal bir önlemdir.
- **🎤 Mikrofon:** Sesli görüşme için.
- **🔔 Bildirimleri okuma:** "WhatsApp'a kim yazmış" için. Burada da kısıtlı ayar uyarısı çıkarsa aynı yöntemi uygula.
- **📣 Bildirim gösterme**, **👥 Rehber**, **🎬 Videolar:** İsteğe bağlı.

### 4. (İsteğe bağlı) Video fabrikası → YouTube
Nova'nın video fabrikasının videolarını indirebilmesi için:
1. GitHub → Settings → Developer settings → **Fine-grained tokens** → *Generate new token*.
2. *Repository access* kısmında sadece `video-factory`'yi seç. *Permissions* kısmında **Contents: Read-only** ver.
3. Token'ı Nova → ⚙️ → **GitHub token** alanına yapıştır.
4. Tablette YouTube uygulamasında kanalına giriş yapmış olmalısın.

## ❓ Sorun giderme

- **Nova "Ekran kontrolü kapalı" diyor:** Erişilebilirlikte Nova'yı kapatıp aç. Bazı tabletler
  pil tasarrufu için servisleri kapatır: Ayarlar → Pil → Nova → **Kısıtlama yok**.
- **Sesli görüşme çalışmıyor:** Google uygulamasının yüklü ve güncel olduğundan emin ol
  (konuşma tanıma onu kullanır). Türkçe ses paketi: Ayarlar → Dil → Metin okuma.
- **Bankacılık gibi bazı uygulamalarda ekran siyah görünüyor:** O uygulamalar ekran görüntüsünü engeller; bu normal.
- **Bir hata mesajı aldın:** ⚙️ → İşlem kaydı ekranının görüntüsünü Claude'a gönder.

## 🔧 Geliştirici notları

- Kaynak kodu: `app/src/main/java/com/nova/asistan/`. Güvenlik kuralları `Guvenlik.kt` dosyasında.
- APK'yı GitHub Actions (`.github/workflows/nova-apk.yml`) derler ve `nova-apk` sürümü olarak
  yayınlar. Elle derlemek için: `./gradlew assembleRelease` (Android SDK gerekir).
- Model: Claude Opus 5.5. Zekâ seviyesi ⚙️'den değiştirilebilir (Hızlı / Dengeli / Derin).
- `nova.keystore` sadece güncellemelerin eskisinin üzerine kurulabilmesi içindir (şifre: `novaasistan`).
  Depo özel olduğu için sorun değil. Depoyu herkese açarsan yeni bir anahtar oluştur.
