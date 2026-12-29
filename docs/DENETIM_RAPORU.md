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
| Prova | Resim | Çizim (18 makine) | Bellek | Sonuç |
| --- | --- | --- | --- | --- |
| Short, 65 sn (eski uzunluk) | 3.908 (4K, 2160x3840) | makine başına 13-25 dk | 6,3 / 16 GB | 103 MB, kalite kontrolü geçti |
| Short, 40 sn (yeni uzunluk) | 2.384 (4K) | makine başına 8-17 dk | 6,3 / 16 GB | 63 MB, kalite kontrolü geçti |
| Uzun, 7:41 | 27.702 (4K, 3840x2160) | makine başına 41-81 dk, toplam 18,7 makine-saati | 4,4 / 16 GB, 88 GB disk boş | 536 MB, kalite kontrolü geçti |

Sınır 150 dakika, zaman bekçisi 105. dakikada kendiliğinden sadeleştirir. **Yani 4K 60 kare sürdürülebilir**, çünkü bilgisayar her 3-4
resimden birini çiziyor, aradakileri hareketten hesaplıyor. Yedek ayarlar: 4K60 → 1080p60 → 1080p30 → 2D.
Shorts artık 35-40 sn: çizim yükü yaklaşık %40 azaldı.

## 6. Videodaki 13 araç (24 Aralık akşamı incelendi)
| Araç | Karar |
| --- | --- |
| HyperFrames | 3 geçiş efekti uyarlandı |
| Blender, FFmpeg | Zaten sistemin kalbi |
| Chatterbox, Kokoro | Kokoro (Ses 3) artık ana ses, bir kopyası kendi depomuzda; Chatterbox yedek |
| WhisperX (kardeşi faster-whisper) | Her sahneyi dinleyip kelimeleri denetler, altyazı saatini verir |
| LosslessCut | Fikri zaten var: parçalar yeniden sıkıştırılmadan birleşiyor |
| Manim, Three.js, MoviePy | Aynı işi Blender ve kendi kodumuz daha iyi yapıyor |
| Wan 2.2, ComfyUI | Güçlü ekran kartı ister; ücretsiz makinelerde yok |
| AudioCraft (müzik) | Lisansı para kazanan videoya izin vermiyor |
| Fish Speech | Kendi özel lisansı var; Chatterbox/Kokoro daha serbest |

## 7. Kalan riskler
- GitHub'ın ücretsiz makineleri açık depoda sınırsız, ama şartlarında "aşırı kullanım" yasağı var. Kısıtlanırsa otomasyon kendiliğinden hafif ayara iner; tamamen kapanırsa 2D devam eder.
- Ücretsiz yapay zekâ kotaları değişebilir. Üç ayrı sağlayıcı + rafta hazır senaryolar var.
- Short'a tıklanabilir "İlgili video" ve yorum sabitleme YouTube API'sinde yok: elle yapılır (isteğe bağlı).
- Yazılım hatasız olamaz: testler bilinen hataları yakalar, bilinmeyeni yakalamayı garanti etmez.
- İzlenme garantisi yok. Uzun videolar yeni kanalda az gösterilir; kapak ve başlık bunu iyileştirebilir, kesinleştiremez.

## 8. İlk 3D uzun video incelendi (25 Aralık) ve düzeltilenler
- Kapakta konunun kendisi yoktu (elmas videosunda elmas görünmüyordu): artık kapak, hikâyenin ana nesnesini göstermek zorunda; "yabancı biri konuyu anlar mı" puanı düşükse yeniden yazılıyor.
- Gerçek elmas ve yüzük modelleri eklendi. Uzun videoda her bölümde kıyafet değişiyor, yabancı kişiler daha sık çıkıyor. Beyaz parlama geçişi yumuşatıldı.
- YouTube kapağı ilk seferde almazsa bu sessizce kayboluyordu: artık saklanıyor ve sonraki günlük kontrollerde yeniden deneniyor (en çok 8 kez).
- Ses motorundan sonra Blender'ın da bir kopyası kendi depomuzda (models). GitHub yapı taşları yeni sürüme geçirildi; 3D prova yeni sürümlerle geçti.

## 9. Son hata taraması (25 Aralık akşamı)
Yapılan: son üretimlerin bütün kayıtları okundu; 26.900 satır kod ve 15 iş akışı tarandı; 28 test takımı çalıştırıldı; rastgele hazırlanan 7.700 film planı,
bilerek bozulan 14 hafıza dosyası ve 2031'e kadar her günün yayın saati denendi. Bulunup düzeltilenler (hepsinin testi var):
- Yarıda kesilmiş bir hafıza dosyası kaydedilirse sonraki her üretim durabilirdi: artık son sağlam hali korunuyor.
- Görüntü kalitesi iki başarısız 3D filmden sonra düşüyor, ama tek başarıda hemen geri çıkıyordu; makineler kalıcı yavaşlasa üç videodan ikisi 2D olurdu. Artık altı iyi filmden sonra bir kez deniyor.
- Hep meşgul olan "en iyi yazar" yüzünden akşam vardiyaları boş geçiyordu: artık birkaç gün sürerse yeni yazar seçiliyor. Cevap vermeyen yazara aynı üretimde tekrar tekrar sorulmuyor.
- Film planlayıcısındaki çok nadir bir çökme (7.700 denemede 2) giderildi.
- İzlenme kayıtları yıllar içinde gereksiz büyümüyor; istatistik 200 yerine son 400 videoya bakıyor; durum sayfasında eksik kalan "yedek senaryo" satırı geri geldi.
- Bir cümle "kardeşler (erkek)" derken ekrana kadın gelebiliyordu: ekrandaki kişi artık cümleyle çelişmiyor.

## 10. 26 Aralık: ilk gerçek Short'un incelenmesi ve Avrupa dilleri
Peter Rabbit Short'unda bulunan ve düzeltilenler:
- Kadın kahramanlı hikâyede seçilen anlatıcı yerine internet sesi okudu (pakette kadın sesi yok). Artık her videoda tek anlatıcı var.
- Yazar odasının senaryosu düzeltilirken 101 kelimeden 140'a uzadı ve sınavdan bu yüzden kaldı. Artık uzatan düzeltme alınmıyor, uzun kalan kısaltılıyor.
- Sınavdan sonra raftaki hazır senaryo yerine eski ekip yazdı (raf boş görünüyordu). Artık önce raf geliyor.
- Üstteki başlık yazısı ile büyük "250" üst üste geldi; başlık artık büyük yazı gelmeden kalkıyor ve Short bir kişiyle açılıyor.
- "She" deyince kahramanın yerine başka bir kadın çıkıyordu; düzeltildi. İki altyazı kelimesi bir an üst üste gelebiliyordu; düzeltildi.
Başlık ve açıklama dilleri nüfusa göre (Eurostat, 1 Ocak 2026): Almanca, Fransızca, İtalyanca, İspanyolca, Lehçe, Ukraynaca, Rumence, Felemenkçe, Portekizce.
`languages.py` her gün en yeni videolardan 4 tanesine eksik dillerini ekler; eski videolar da böyle tamamlanır.
- Seslendirme kusursuz olduğu halde "yirmi bin dolar" ile "$20,000" farklı sayılıp ses çöpe gidiyordu; sayılar artık okundukları gibi karşılaştırılıyor.
- Short uzunluğu artık söylenen kelimeyle ölçülüyor ("$178 million" altı kelime). Uzun kalırsa bir okuyucu çıkarılacak cümleyi seçiyor, yine uzunsa ses en çok onda bir hızlanıyor.
- Groq, Gemini ve OpenRouter'ın günlük hakkı biterse dördüncü ücretsiz kaynak (Cloudflare) devreye giriyor. Denendi, 9 dilde çeviri yaptı.
- Bir gün elle ikinci Short gerekirse: Actions > Shorts > Run workflow > "second". Çalışan bir üretimi iptal etmek 2D sürümü yükletebilir; iptal gerekiyorsa "force cancel" kullanılır.

## 11. 27 Aralık: üretim zamanı yetmedi, sebebi ve çözümü
- Ücretsiz yazarlar bazen cevabı 10-15 dakikaya yayıyordu; uzun video işi 200 dakikalık sınıra takıldı. Artık her cevabın, yazar odasının (uzun 85, Short 45 dk) ve 3D film planının (en çok 18 dk) kesin süresi var; iki kez geç kalan yazar o gün bir daha çağrılmıyor.
- Üretim işine daha çok zaman verildi (uzun 290, Short 170 dk).
- Short konularında önce herkesin tanıdığı markalar seçiliyor; açılış cümlesi zayıfsa daha güçlüsüyle değişiyor.

## 12. 27 Aralık gecesi: ilk 15 saniye ve uzun video konuları
- KFC Short'unun grafiği: izleyicinin yarısı 4-16. saniyede (sayıların anlatıldığı 2. sahnede) çıktı, "So why chicken?" sorusundan sonra kaldı. Artık 2. sahnede hikâye başlıyor; "parmak testi" (room.swipe) zayıf cümleleri buluyor; ilk 15 saniyede görüntü daha sık değişiyor.
- YouTube Analytics API açılırsa kanal bu grafikleri kendisi okur (insights.curves) ve yazarlara kendi en iyi/en kötü açılışlarını gösterir (learn.openings).
- Uzun videoların yaklaşık üçte biri "gündelik soru" (THE EVERYDAY QUESTION) türünde: 24 konu, hepsinin Vikipedi makalesi kontrol edildi. Sonrasına kendi izlenme sayıları karar verir.

## 13. 28 Aralık: abonelik bitmeden önceki son kontrol
- Hikâyede rengi söylenen eşya o renkte çiziliyor ("pembe kalem" artık pembe). Tükenmez kalemin kendi modeli var.
- "Showroom" sahnesinde alakasız araba yerine hikâyenin eşyası dönüyor; araba yalnız araba hikâyelerinde.
- Short'un ilk saniyelerindeki yazıda marka adı da var. Dik kapaklarda eşya kesilmiyor, ağzı kapatmıyor. Uzun videodaki soru yazısı altyazının üstüne binmiyor.
- "E. Dean Butler", "Dr.", "U.S." gibi kısaltmalar cümleyi artık ikiye bölmüyor (doğruluk hakemi yarım cümleleri atıyordu).
- Hazır raf bittiğinde sınavın çıtası biraz iner (yalnız iyi okunan, bilgisi doğrulanmış metinler için), yani yedek hiç boş kalmaz.
- Senaryo deposu, günün videosu yazılırken bekliyor.

## 14. 29 Aralık: daha büyük konular, daha derin görüntü, boşa giden senaryolar
- Yeni konu türü "Tuhaf hamle" (THE STRANGE MOVE): birinin parayla yaptığı delice görünen şey, sebebi sonda söyleniyor. 29 gerçek konu, hepsinin Vikipedi makalesi kontrol edildi. Short'ların yaklaşık yarısı bu türden seçiliyor; sonrasına kendi izlenme sayıları karar verir.
- Işık: sıcak alçak güneş, serin gölgeler, odalarda pencere ışığı; bazı sahnelerde önde bulanık yapraklar; kamera daha canlı süzülüyor.
- 29 Aralık'ta bitmiş senaryolar "sınavı yapacak yapay zekâ boş değil" diye çöpe gidiyordu. Artık `bank/wait_*.json` olarak bekliyor ve bir sonraki vardiyanın ilk işi onların sınavı oluyor (bank.examine). Sınavsız senaryo yine asla videoya dönüşmez.

## 15. 30 Aralık: ses ile resim birbirine uyuyor, saçma görüntülerin denetçisi
- Artık iki sabit anlatıcı var: ana kişi erkekse am_michael (3 numaralı ses), kadınsa af_heart (`toy/voices/af_heart.pt`, Kokoro, Apache 2.0, kendi depomuzda). Bir videoda iki ses olmaz. Kadın sesi çalışmazsa yedeği de kadın sesidir.
- Ana kişinin kadın mı erkek mi olduğuna seslendirilen kelimeler karar verir (she/he), yazarın tahmini değil.
- Tek başına görünen yabancı kişi anlatıcıyla aynı cinsiyette; hikâye özellikle karşı cinsten birini anıyorsa o kişi ağzı kapalı görünür.
- Yanındaki kişi yere ve cümleye uyar: ofiste aşçı sözleşme imzalamaz, çocuklara verilen şey silindir şapkalı adama gitmez, askerler asker gibi görünür, kendi mutfağında duran kimse aşçı olmaz.
- Başka bir şey için söylenen renk ("duvar kâğıdı siyah oldu") hikâyenin eşyasını boyamaz.
- 29 yeni eşya (puding, kule, ataş, kömür, buz, fıçı, patates, fare, kumaş, çay, yumurta, muz, at, satranç, taş para, pantolon, çorap ...): önceden bunların yerine para torbası çıkıyordu.
- `toyplan.audit` her filmin planını çizimden önce bu kurallara göre kontrol eder ve düzeltir.
