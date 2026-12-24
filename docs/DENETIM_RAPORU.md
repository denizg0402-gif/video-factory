# Denetim raporu (24 Aralık 2026)

## 1. Güvenlik
| Bakılan | Sonuç |
| --- | --- |
| Depodaki bütün dosyalar + bütün geçmiş (465 kayıt, 2.221 dosya sürümü) | Anahtar, token, şifre **bulunmadı** |
| YouTube anahtarı (`yt_token.enc`) | Şifreli duruyor; açmak için GitHub Secrets'taki istemci sırrı gerekiyor |
| Çalışma kayıtları (loglar) | Artık her hata yazısı `safe.py` temizleyicisinden geçiyor; anahtarlar adreste değil başlıkta gidiyor |
| `BAKIM.md` | Google hesap adı yazıyordu, silindi |
| `site/*.html` | İletişim e-postası duruyor: Google'ın izin sayfası bunu istiyor (bilinçli) |
| Pexels anahtarı | Hiçbir yerde kullanılmıyordu; kod ve iş akışlarından çıkarıldı |
| Test iş akışı | Yazma izni kapatıldı (sadece okur) |
| Her kod değişikliğinde | `python safe.py scan` anahtar arar; bulursa test kırmızı olur |

## 2. Kapatılan sessiz hatalar
| Eskiden | Şimdi |
| --- | --- |
| Günün hafızası (konu geçmişi, yükleme kaydı) tek denemede kaydediliyordu; iki iş çakışırsa ses çıkmadan kayboluyordu | `save.sh`: 6 deneme, karışan dosyayı onarır, olmazsa iş kırmızı |
| YouTube bağlantısı ölürse iş yeşil görünüyordu | Kırmızı + bildirim; bitmiş video sıraya girer |
| 429/403 (çok istek) hatası videoyu düşürüyordu | Bekleyip yeniden dener; kota bittiyse video ertesi çalıştırmaya kalır (`again` işi) |
| Yarım yüklenen video yayına girebilirdi | Süre YouTube'dan okunur; kısa ise silinir, yeniden yüklenir |
| Bozuk hafıza dosyası sessizce sıfırlanıyordu | Kopyası saklanır, uyarı yazılır |
| ffmpeg paketi inmezse gün kaybediliyordu | İkinci kaynak (GitHub); her testte deneniyor |
| 3D çizim biterse/bozulursa haber yoktu | Uyarı + bildirimde not; video 2D çıkar |

## 3. Yayın kapısı (`prepublish.py`)
"$12 BILLION MILLION DOLLAR DAY" hatasının sebebi: eski kod bir sayı ile bir cümleyi kontrolsüz yapıştırıyordu. O kod silindi.
Şimdi yüklemeden hemen önce: çift ölçek/para, yazım (75 bin kelimelik sözlük), taşma, tekrar, yarım cümle, reklam dostu olmayan kelime,
başlıkta hashtag. Bozuksa başka kelimelerle **yeniden çizilir**; olmazsa doğruluğu kesin bir yazı konur; o da olmazsa video gizli kalır.
Etiket yazısı en az 62 px (1280x720) / 92 px (dikey) ve en çok 20 harf; sığmıyorsa hiç konmaz.

## 4. Çeşitlilik (`variety.py`)
Her video nasıl göründüğünü deftere yazar; sıradaki video en uzun süredir kullanılmayanı seçer:
7 kapak düzeni, sağ/sol taraf, 10 yüz ifadesi, 6 açılış sahnesi, 63 mekân (anlam ağırlığıyla), 52 oyun, 13 geçiş, 8 stüdyo fonu.

## 5. 4K 60 kare: ölçülen süreler
@@TIMES@@

## 6. Kalan riskler
- GitHub'ın ücretsiz makineleri açık depoda sınırsız, ama şartlarında "aşırı kullanım" yasağı var. Kısıtlanırsa otomasyon kendiliğinden hafif ayara iner; tamamen kapanırsa 2D devam eder.
- Ücretsiz yapay zekâ kotaları değişebilir. Üç ayrı sağlayıcı + rafta hazır senaryolar var.
- Short'a tıklanabilir "İlgili video" ve yorum sabitleme YouTube API'sinde yok: elle yapılır (isteğe bağlı).
- Yazılım hatasız olamaz: testler bilinen hataları yakalar, bilinmeyeni yakalamayı garanti etmez.
- İzlenme garantisi yok. Uzun videolar yeni kanalda az gösterilir; kapak ve başlık bunu iyileştirebilir, kesinleştiremez.
