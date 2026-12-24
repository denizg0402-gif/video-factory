# Boardroom Tales - Bakım Rehberi

Bu otomasyon her gün kendi kendine çalışır. Bu rehber, bir şey ters gittiğinde ne yapacağını anlatır.
Telefonuna bildirim gelmiyorsa her şey yolunda demektir.

## Her gün ne olur

- Günde 8 deneme saati var (04:17, 05:51, 07:43, 10:37, 13:07, 16:23, 19:29, 22:53 Türkiye saati). GitHub zamanlanmış işleri bazen saatlerce geç başlatıyor; ilk çalışan videoyu üretir, diğerleri saniyeler içinde atlar (bir gün uzun video, ertesi gün Shorts). Uzun video 22:00'de (pazar 18:00), Shorts 21:00'de (TR) yayına girer; geç kalırsa hazır olduktan 30 dakika sonra.
- Video kalite kontrolünden geçer, sorun varsa baştan üretilir.
- Video kendiliğinden yüklenir; uzun video 22:00'de, Shorts 21:00'de (TR) yayına girer. YouTube 2 Kasım 2026'dan beri denetimsiz API projelerinin yüklemelerini gizliye kilitlemiyor (API revision history), yani elle yüklemeye gerek yok.
- Yine de bir gün kilitlenirse (beklenmiyor) zip dosyası gelir, videoyu elle yüklersin.

## Bildirimler ne demek

| Bildirim | Anlamı | Ne yapmalısın |
| --- | --- | --- |
| "... uploaded to YouTube - goes public ..." | Video yüklendi | Hiçbir şey |
| "... is ready - upload it by hand" | YouTube yüklemeyi kilitledi (2 Kasım 2026'dan beri beklenmiyor) | Bildirime dokun, zip'i indir, videoyu YouTube'a yükle |
| "... FAILED" | O deneme başarısız oldu | Bekle, günün ilerleyen saatlerinde otomatik tekrar denenir |
| "Boardroom Tales: bakim gerekiyor" | Bir anahtar bozuldu ya da video çıkmadı | Bildirimdeki Türkçe talimatı uygula |
| "YouTube code: XXXX" | YouTube bağlantısı kuruluyor | google.com/device adresine kodu yaz |

## Bir anahtarı (API key) değiştirme

1. Bildirimde yazan siteye git, yeni anahtar oluştur.
2. https://github.com/denizg0402-gif/video-factory/settings/secrets/actions adresini aç.
3. Değişecek anahtarın yanındaki kalem simgesine bas, yeni değeri yapıştır, **Update secret**'a bas.

Anahtarların adları: `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `CLOUDFLARE_API_TOKEN`,
`CLOUDFLARE_ACCOUNT_ID`, `NTFY_TOPIC`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`.

## Bilgilerin doğruluğu

Her hikâye yazılmadan önce Wikipedia'dan (ve Gemini çalışıyorsa Google aramasından) araştırılır. Yazar sadece
doğrulanmış bilgileri kullanır, yazılan senaryo da tekrar kaynağa göre kontrol edilir. Açıklamada
"Sources checked" satırı kullanılan kaynakları gösterir.

Gemini anahtarının kotası dolarsa Google araması devre dışı kalır ama Wikipedia araştırması çalışmaya devam eder.
Yeni Gemini anahtarı için: aistudio.google.com > Get API key > **Create API key in new project**, sonra
GitHub secret `GEMINI_API_KEY`'i güncelle.

## Senaryo testi (video üretmeden)

Yapay zekâ modellerinin düzgün çalışıp çalışmadığını görmek için:
https://github.com/denizg0402-gif/video-factory/actions/workflows/llm_probe.yml > **Run workflow**.
Video üretmez, YouTube'a bir şey yüklemez. Sonuç depodaki `probe_result.json` dosyasına yazılır.

## Tam deneme (yayınlamadan)

Gerçek servislerle bütün bir video üretip yayınlamadan sonucu görmek için `tests/dryrun_trigger.txt` dosyasına
`long` ya da `short` yazıp kaydet (GitHub'da dosyayı açıp kalem simgesiyle düzenleyebilirsin). Video üretilir,
YouTube'a yüklenmez. Videonun kendisi 5 gün boyunca Actions > Dry run > Artifacts altından indirilebilir.
3D provası için `tests/dryrun3d_trigger.txt` (örnek: `story=S02 images=0`); sonuç Releases > **Workbench** altındadır.

## YouTube bağlantısı koparsa

1. https://github.com/denizg0402-gif/video-factory/actions/workflows/yt_connect.yml adresini aç.
2. **Run workflow** > yeşil **Run workflow**.
3. Gelen bildirimdeki kodu https://www.google.com/device adresine yaz, kanalın bağlı olduğu hesabı seç, izin ver.

## Bir videoyu elle başlatma

- Uzun video: https://github.com/denizg0402-gif/video-factory/actions/workflows/long.yml > **Run workflow**
- Shorts: https://github.com/denizg0402-gif/video-factory/actions/workflows/shorts.yml > **Run workflow**

## Otomasyonu durdurma

- Sadece YouTube yüklemesini durdurmak: Secrets sayfasında `YT_AUTO_UPLOAD` adında yeni bir secret oluştur,
  değeri `off` olsun. Tekrar açmak için sil.
- Video üretimini tamamen durdurmak: Actions sayfasında "Long Video" ve "Shorts" iş akışlarını aç,
  sağ üstteki **...** menüsünden **Disable workflow** seç. Tekrar açmak için **Enable workflow**.

## Dokunma

- `yt_token.enc` dosyası: şifreli YouTube bağlantısı. Silersen bağlantıyı yeniden kurman gerekir.
- myaccount.google.com/connections sayfasındaki "Boardroom Tales Uploader" erişimi: kaldırırsan
  otomatik yükleme durur.
- Google Cloud'daki "Boardroom Tales" projesi ve boardroom-tales deposu (gizlilik sayfası orada).

## GitHub Actions dakikaları

Depo herkese açık (public) olduğu için GitHub Actions dakikaları sınırsız ve ücretsizdir. Depoyu tekrar gizli
(private) yaparsan ayda 2000 dakika sınırı gelir; bu otomasyon ayda 1000 dakikadan fazla kullanır, o yüzden depoyu
açık bırak. Depoda hiçbir anahtar yoktur, anahtarlar sadece GitHub Secrets'tadır.

## Haftalık rapor ve öğrenme (otomatik)
Her pazartesi 12:17'de tablete "haftalık rapor" bildirimi gelir: abone sayısı (1000 hedefine yüzde kaç), Shorts ve uzun video karşılaştırması, tahmini izlenme saati,
haftalık izlenme, haftanın en iyi videosu. Otomasyon her videonun izlenmesini kaydeder (produced.json) ve
daha çok izlenen hikaye türlerini (örneğin "THE COMEBACK") daha sık seçer; diğerlerini de denemeye devam eder.
Elle yüklediğin videolar da başlıktan tanınır ve sayılır. Senin bir şey yapmana gerek yok.

## Şirket yapısı (studio.py)
Otomasyon bir şirket gibi çalışır:
- **Genel Müdür**: her videodan sonra karar verir: YAYINLA ya da BEKLET.
- **İçerik Müdürü**: hikaye avcısı, araştırmacı, senarist, hikaye editörü, komedi yazarı, uzunluk editörü.
- **Kalite Müdürü**: doğruluk kontrolü, kaynak/web kontrolü, grafik denetçisi, yapımcı, standartlar editörü.
- **Yapım Müdürü**: ses, görüntü, montaj, kalite kontrol.
- **Yayın Müdürü**: paketleyici, çevirmen, kapak denetçisi, başlık/açıklama/etiket denetçisi, yükleyici.
- **Analiz Müdürü**: haftalık rapor ve öğrenme.

Bildirimde kısa bir "yönetim raporu" gelir. "Video ON HOLD" bildirimi gelirse video YouTube'da
liste dışı (unlisted) durur: izle, sorun yoksa YouTube Studio'da "Herkese açık" yap. Bekletme nadirdir:
sadece başlık yoksa, video çok kısa/uzunsa, yapımcı puanı 5'in altındaysa ya da çok bilgi doğrulanamadıysa.

## Yayın kapısı (prepublish.py)
Yüklemeden hemen önce son kontrol: kapakta çift para/ölçek kelimesi ("BILLION MILLION"), yazım hatası, taşma, telefonda okunmayacak
kadar küçük etiket; başlıkta hashtag, yarım kelime, reklam dostu olmayan kelime. Bozuk kapak başka kelimelerle yeniden çizilir, bozuk
başlık kontrol edilmiş yedek başlıkla değişir. Hiçbiri olmazsa video liste dışı kalır ve bildirim gelir.

## 3D stüdyo (toy/)
Her video önce 2D yapılır, sonra 18 makine aynı hikâyeyi 3D çizer (4K, saniyede 60 kare). 3D yetişmezse 2D video çıkar: gün boş kalmaz.
Üst üste iki 3D denemesi olmazsa otomasyon kendiliğinden daha hafif ayara iner (4K 60 → 1080p 60 → 1080p 30). Elle değiştirmek için
`toy/settings.json`. Kapak düzeni, yüz ifadesi, açılış sahnesi, mekân ve renkler her videoda değişir (variety.py; kayıt: produced.json "style").

## Ses (voicebox.py)
Anlatıcının sesi `toy/settings.json` içindeki `"voice"` ile seçilir: `edge` (Microsoft'un ücretsiz web sesi), `chatterbox` ya da `kokoro`
(ikisi de kendi makinemizde çalışır, lisansları para kazanan videoya izin verir). Seçilen ses o gün çalışmazsa sıradaki devreye girer; bir
videoda asla iki ses olmaz. Kendi seslerimizde bir dinleyici her sahneyi yazıya döker; kelime eksikse sahne yeniden okunur.

## Yükleme yarıda kalırsa
Bitmiş video çöpe gitmez: sıradaki çalıştırma onu indirme sayfasından alıp tekrar yükler ("again" işi). İş kırmızı görünür ve bildirim gelir.

## Short'tan uzun videoya
Her Short'un açıklamasında ona en yakın uzun video yazar. Tıklanabilir "İlgili video" bağlantısını YouTube programlara açmadı; istersen
Studio'dan elle ekle, hangisi olduğu DURUM sayfasında yazar.

## Yedek senaryo deposu ve "videosuz gün olmasın" kuralı
- Her pazar akşamı (21:17) otomasyon 2 hazır, doğruluğu kontrol edilmiş Short senaryosu yazıp bank/
  klasörüne koyar (en fazla 3). Bir sabah bütün yapay zekalar çalışmazsa video bunlardan biriyle yapılır.
- Uzun video iki denemede de yapılamazsa, o gün yerine bir Short yapılır. Kanal hiçbir gün boş kalmaz.

## İkinci şans (rescue.py)
Bir video yayından 2 gün sonra hâlâ çok az izlendiyse (uzun video 60, Short 150 izlenmenin altı),
otomasyon onu bir kez yedek başlığına, uzun videoda da yedek kapağına (B) geçirir. Yedek başlıklar da
doğruluk kontrolünden geçmiş başlıklardır. 5 günden eski videolara dokunulmaz. Yapılan değişiklikler
rescue_log.json dosyasına yazılır. Uzun videoların açıklamasında bir önceki uzun videoya "Watch next" linki var.

## Günde asla iki video
Yüklemeden önce otomasyon YouTube'a sorar: "kanala bugün video yüklendi mi?" Yüklendiyse ikinci video
yüklenmez (bir çalıştırma yarıda kesilip kaydını yazamasa bile). Kayıt her durumda kaydedilir.

## Shorts formülü (rakip analizi, docs/RAKIP_RAPORU.md)
Shorts 35-40 saniye (24 Aralık 2026'dan beri; önceden bir dakikaydı), 6 sahne, tek fikir ve en çok izlenen çizgi-hikaye Shorts'larının kalıbıyla yazılır: şaşırtıcı bir gerçekle
açılış, kısa kurulum, alay eden/şüphe eden insanlarla tırmanış, "Peki neden?" anı, "You see," + gündelik bir
benzetme, ironik son. Başlıklar "Why ... / The ... That ..." tarzında, cevabı vermez. Her kesmede hafif bir ses.

## Hikaye tohumları (story_seeds.py)
Yapay zeka hikaye avcısı bazen olmayan anekdotlar uyduruyordu (doğrulanamayınca günün kotası boşa gidiyordu).
Artık önce 200 ünlü, belgelenmiş iş hikayesinden (her birinin Wikipedia makalesi var) o günün açısına uyan ve
daha önce anlatılmamış olan seçilir; hepsi bitince yapay zeka avcısı devreye girer. Yeni hikaye eklemek için
listeye bir satır eklemek yeterli.

## Yorum masası (comments.py)
Her gün son 10 videonun yorumlarını okur (sadece okur: cevap yazmaz, silmez). Spam'i atlar. İzleyicilerin
istediği markalar ("Nokia'yı yap!") hikaye avcısına öneri olarak gider; pazartesi raporunda yorum sayısı,
en beğenilen yorum ve istekler yazar. Kayıt: viewer_requests.json (kullanıcı adı tutulmaz).

## Tempo ölçümü
Genel müdür her videoda görüntünün 10 saniyede kaç kez değiştiğini ve hiçbir şeyin değişmediği en uzun
anı ölçer; çok uzun durgun an varsa raporda uyarır. Grafikler bitince kamera yavaşça yaklaşır, uzun
grafiklerde yakın plana kesilir.

## YouTube kuralları ve para kazanma
- Her yüklemede YouTube'un "Değiştirilmiş veya yapay içerik" sorusu **Evet** işaretlenir (test bunu her
  değişiklikte kontrol eder; yayın saati ayarlanırken de silinmez). "Çocuklar için yapılmadı" da işaretlenir.
- Bu etiket para kazanmaya engel değildir. YouTube'un baktığı şey içeriğin özgün ve değerli olması:
  araştırma + doğruluk kontrolü, kendi çizdiğimiz karakterler, her videoya özel müzik, kaynaklar açıklamada.
  Açıklamada dürüst bir satır var: karakterler, animasyon ve müzik kanalın kendi işi; senaryo ve ses yapay zeka
  yardımıyla.
- Genel müdür ayrıca bakar: başlıkta/açıklamada reklamı kısıtlayan kelime (uyuşturucu, şiddet...) varsa video
  bekletilir; anlatımda çok varsa ya da başlık önceki bir videoya çok benziyorsa uyarı verir.

## Görünüm ve ses (14 Aralık güncellemesi)
- **Karakter (rig.py):** Karakter artık çöp adam değil, çizgi film insanı. Tek parça kalın siyah dış çizgisi var. Bunu animatörlerin "önce çizgi, sonra renk" tekniği sağlıyor: önce bütün parçaların çizgisi çiziliyor, sonra renkleri. Omuz yuvarlak; kol ceketin içinden çıkıyor, çünkü kollar çizilmeden önce omuzdaki ceket kaydedilip sonra geri konuyor. Böylece hiçbir açıda boşluk ya da dikiş kalmıyor. Ayrıca dirsek, beyaz manşet, eldiven el, kulak, burun, ten rengi (5 ton), saç rengi ve ceketin gölge tarafı var.
- **Netlik:** Yakın çekimde karakter büyütülmüyor, o boyutta yeniden çiziliyor (Puppet.tier, %12'lik adımlarla). Kamera kafanın ve şapkanın üstünü hiç kesmiyor (scene._camera headroom).
- **Kodlama:** Ara dosyalar CRF 16. Son dosyada Shorts için medium/CRF 18, uzun video için faster/CRF 20 kullanılıyor, ikisi de `-tune animation`. Ses AAC 256k ve 48 kHz (fx.final_encode). Uzun videoda 1080p'ye büyütmeden sonra hafif keskinleştirme yapılıyor.
- **Ses:** Seslendirme radyo zincirinden geçiyor: 80 Hz altı kesiliyor, çamur azaltılıyor, netlik artırılıyor, "s" sesleri yumuşatılıyor, 3:1 sıkıştırma uygulanıyor. Sonra -14 LUFS'e ayarlanıyor; bu, YouTube'un çalma seviyesi. Müzik sesin 16 LU (Shorts) ya da 19 LU (uzun video) altında duruyor.
- **Altyazı:** Shorts'ta Archivo Black 100 punto kullanılıyor. Söylenen kelime sarıya dönüp "pop" yapıyor. Uzun videoda Poppins Bold kullanılıyor. Fontlar fonts/ klasöründe, OFL lisanslı.
- **Başlık:** Başlık kuralları vidIQ'nun 2026 araştırmasına dayanıyor. Somut bir hikaye vaadi veren başlık seçiliyor. Soru işaretiyle biten başlıklar ve "Secret / Empire / Money Machine" gibi belirsiz kelimeler eksi puan alıyor (agents.title_score / pick_title). Kapak yazısında sayı neyi saydığını söylüyor, boş sıfatlar ise yasak.
- **Test:** tests/look_test.py.
- **Ses servisi:** Microsoft'un ücretsiz ses servisi, arka arkaya çağrılınca bağlantıyı kesebiliyor (kod 1006). 14 Aralık denemesinde yaklaşık 100 çağrının 29'u en az bir kez kesildi, hepsi yeniden denemeyle düzeldi. Artık çağrılar arasında 0,7 saniye ara var (VOICE_GAP). Yedek sese geçmeden önce de 8 deneme yapılıyor, toplam bekleme yaklaşık 3 dakika.
- **Başlıkta marka:** Model markayı başlığın önüne yapıştırırsa ("Montgomery Ward The ...") araya otomatik olarak iki nokta konuyor (agents.fix_brand_glue).

## 15 Aralık güncellemesi
- **Omuz:** Ceket ve iki üst kol artık tek siluet olarak çiziliyor; siyah çizgi bunların birleşiminin etrafından geçiyor. Kol hangi açıda olursa olsun omuzdan büyüyor: çentik yok, "yerinden çıkmış" görüntü yok. Ön kollar gövdenin önünden geçerken kendi çizgisini alıyor; aşağıdaki üst kolda bir kıvrım çizgisi var. Test: tests/look_test.py, omuzda 4 açıda iz yok.
- **Canlılık:** Gözlerde beyazlık, iri göz bebeği ve parıltı var. Gölgeler renk tonlu (ten sıcak, kumaş soğuk), ceketin ışık alan kenarında parlaklık, saçta parlak bir şerit, alında hafif parlama var.
- **Kadın karakterler:** Uzun saç, küt kesim, atkuyruğu ya da topuz; kirpik, ruj, küpe, bluz ve kolye; yarısında etek. Kalabalıklarda yaklaşık %40 kadın var.
- **Ses karakteri izliyor:** Hikaye bir kadın hakkındaysa (anlatıcının kendi metninde she/her, he/his'ten belirgin şekilde fazlaysa) karakter kadın çiziliyor ve kadın anlatıcı Ava konuşuyor. Erkek hikayelerinde Andrew konuşuyor. Yedek Piper sesi de cinsiyete göre seçiliyor (ryan / lessac). Karakterler kendileri konuşmuyor, hikayeyi tek anlatıcı anlatıyor. Ses ten rengine göre seçilmiyor; bu basmakalıp olurdu.
- **Ekstra doğruluk katmanı (sayı masası):** Bütün yazarlardan sonra, seslendirmeden hemen önce çalışıyor. Anlatıcının söylediği her sayı ve yıl araştırma metninde geçiyor mu, kod kontrol ediyor. Geçmiyorsa cümle bir kez düzeltiliyor; düzeltme de geçmezse cümle siliniyor. Bir sahnenin tek cümlesi asla silinmiyor ve hikayenin %15'inden fazlası kesilmiyor.
- **İngilizce editörü:** LanguageTool (açık kaynak dil denetimi, ücretsiz) bütün anlatımı tek istekte tarıyor. Yalnızca tek ve net önerili dil bilgisi hataları düzeltiliyor (an/a, there/their, tekrarlanan kelime). İsimler, markalar ve sayılar asla değişmiyor. Servis çökerse video yine çıkıyor.
- **Yayın saati:** Uzun video 19:00 UTC (22:00 TR, New York 14:00), Shorts 18:00 UTC (21:00 TR, New York 13:00). Değiştirmek için YT_PUBLISH_HOUR_LONG_UTC / YT_PUBLISH_HOUR_SHORT_UTC kullanılıyor.
- **Shorts:** Hedef 92-112 kelime, 35-40 saniye, 6 sahne: izleyicinin gözü ekrandan ayrılmasın. Video en büyük ters köşeyle bitiyor, sonunda ders yok, başa dönüyor. Yorum sorusu açıklamanın ilk satırında.
- **Haftalık sağlık kontrolü:** Artık iki anlatıcı sesini ve LanguageTool'u da kontrol ediyor.

## 15 Aralık akşam güncellemesi: duygular, kapılar, strateji beyni
- **Kollar** yaklaşık %10 kısaldı.
- **Duygular (rig.py):** 10 duygu var. Her birinin kendi göz kapağı, göz bebeği, kaşı, ağzı, işareti ve beden hareketi var.
  - Mutlu: gülen gözler. Coşkulu: gözler kısılı.
  - Hayran (yeni, olumlu şaşkınlık): kocaman gözler ve yıldızlar.
  - Şok (kötü sürpriz) ve endişe: aşağı kayan ter damlası. Endişede kıpır kıpır hareket ve titrek ağız da var.
  - Öfke: öfke işareti, öne eğilme. Üzgün: düşük kapaklar, öne eğik kafa, yavaş hareket.
  - Kendini beğenmiş: yarı kapalı kapaklar, geriye yaslanma. Düşünceli: yukarı bakan gözler.
- **Oyunculuk yönetmeni (acting.py):** Sahnenin cümlesi iyi haber mi kötü haber mi, kelimelerden okuyor. İyi haberde ter ya da endişe çıkmaz ("şok" yüz "hayran"a döner), kötü haberde gülme olmaz.
  - Arka plandaki kalabalık sahnenin havasına uyar.
  - Grafik sunucusu da sayının anlamına göre tepki verir: rekor bir sayaçta artık terlemiyor.
- **Kalite kapıları (gates.py):** Metin seslendirmeden önce 8 kapıdan sırayla geçiyor:
  1. Doğruluk: her sayı ve yıl araştırmada geçmeli; yıllar birebir tutmalı.
  2. Temiz dil: küfür ve reklamverene uygun olmayan kelime yok; ilk saniyelerde hafif kelime bile yok.
  3. Dil bilgisi: LanguageTool.
  4. Doğal İngilizce: yerli editör okuması, devrik cümle yok.
  5. Sade anlatım: 30 kelimeyi geçen cümle yok, jargon açıklanıyor.
  6. Açılış vaadi: ilk saniyelerde markanın adı geçiyor.
  7. Süre: uzun video en az 8 dakika, yani reklam arası mümkün.
  8. Oyunculuk.
- **Kapı kuralı:** Her kapı önce kontrol ediyor, geçemezse onarıyor ve tekrar kontrol ediyor. Onarılamazsa metin seslendirmeye gitmiyor; yedek plan devreye giriyor. Depodaki yedek senaryolar da aynı kontrollerden geçmek zorunda.
- **Konu hafızası:** Geçmiş kaydına hikayenin Wikipedia sayfası da yazılıyor ("[wiki:...]"). Aynı hikaye farklı kelimelerle anlatılsa bile tekrar sayılıyor.
- **Strateji beyni (strategy.py):** Kanalın ana nişi iş dünyası hikayeleri. Komşu nişler sırasıyla:
  - ürünlerin doğuşu (products)
  - ünlü reklamlar (marketing)
  - para, balonlar ve dolandırıcılıklar (money)
  - teknoloji iş tarihi (tech)
- **Strateji beyni nasıl karar veriyor:** Her hafta kalan hikaye stokuna ve izlenmelere bakıyor. Konu karışımını haftada en fazla 10 puan değiştiriyor; ana niş hikayesi oldukça en az %30 kalıyor. Kararlarını gerekçesiyle strategy.json'a ve haftalık rapora yazıyor. Yapay zeka çağırmıyor, kotası yok, hata vermez.
- **Testler:** gates_test, strategy_test, look_test (duygular).

## 16 Aralık taraması (hata avı)
- **Yedek senaryo deposu:** Testler gerçek depoya dokunup yedek senaryoları silmişti. Geri yüklendi ve depo yeni kurallarla yeniden dolduruldu. Duman testi artık geçici bir depo, geçici bir geçmiş ve geçici bir başarısız-hikaye listesi kullanıyor.
- **Strateji ısınması:** İlk 12 video her zaman ana nişten (iş hikayeleri) geliyor; YouTube önce kanalın ne olduğunu öğreniyor. Komşu nişler ondan sonra açılıyor. Performans Shorts ve uzun videoda ayrı ayrı karşılaştırılıyor.
- **Kapıdan dönen hikaye:** Bir kalite kapısından geçemeyen hikaye o gün için kaydediliyor (failed_stories.json). İkinci deneme ve Shorts yedeği başka bir hikaye seçiyor.
- **Ücretli ürün yerleştirme:** YouTube 16 Kasım 2026'dan beri boş bırakılan alanı "beyan edilmemiş" sayıyor. Her yüklemeden sonra "ücretli ürün yerleştirme yok" beyanı ayrı bir çağrıyla gönderiliyor; reddedilse bile yükleme durmuyor.
- **Kapak yüzü:** Kapakta gözler açık. Coşkulu yüzün gözleri kapalı olduğu için artık "hayran" yüz kullanılıyor.
- **"The X Company" markaları:** Açılış kapısı artık "the" kelimesini marka sanmıyor.
- **Yedek depo yenilendi:** Bugünkü kurallara uymayan eski yedek senaryolar artık depodan atılıyor; depo onların yerine yenilerini yazıyor. Şu an depoda 3 senaryo var, üçü de kapılardan geçiyor: Montgomery Ward, Coca-Cola Noel Baba ve Cabbage Patch.
- **Uydurma alıntı kilidi:** Editör yapay zekaları, araştırmada olmayan bir cümleyi yeniden tırnak içine alamıyor. Tırnak içindeki ürün adları ("Blue Coral" gibi) alıntı sayılmıyor.
- **Para tavsiyesi yasağı:** Anlatım izleyiciye "şunu al, buraya yatır" diyemez. YouTube yapay zeka seslerinin finans tavsiyesi vermesini hassas konu sayıyor. Hikayedeki kişilerin sözleri bu yasağa girmiyor.
- **Tık tuzağı başlık kuyrukları siliniyor:** "You Won't Believe", "Will Shock You", "Gone Wrong" gibi kuyruklar başlıktan atılıyor.
- **Marka takma adları:** Açılış kontrolü "Coke" kelimesini Coca-Cola, "Big Mac" ifadesini McDonald's sayıyor.
- **60 gün kuralı:** GitHub, 60 gün hareketsiz kalan herkese açık depoların zamanlanmış işlerini kapatır. Günlük sağlık kontrolü bu işleri her gün yeniden açık tutuyor.
- **Kayıt adımı:** Durum dosyaları ayrı ayrı kaydediliyor. Biri eksik olsa da diğerleri kaybolmuyor.

## 18 Aralık taraması
- **Gemini internet araması kapandı:** Google, ücretsiz anahtarlarda Gemini 3 ile "Google Search" aramasına artık izin vermiyor (429 hatası). Eski kod bu reddi "kota bitti" sanıyor ve Gemini'yi o gün tamamen kapatıyordu. Oysa normal Gemini çağrıları çalışıyor. Artık yalnızca arama özelliği kapanıyor, Gemini yedek yazar olarak açık kalıyor. Doğrulama Wikipedia kaynaklarıyla sürüyor.
- **Eski Gemini adları:** 2.x modelleri yeni anahtarlara kapandı (1 Aralık 2026). Artık Google'ın o gün listelediği en yeni "flash" modelleri kullanılıyor. Gemini 3 yavaş cevap verdiği için bekleme 150 saniyeye çıkarıldı. Üst üste 3 kez zaman aşımı olursa o çalışmada Gemini atlanıyor.
- **GitHub gecikmeleri:** Zamanlanmış işler 5-8 saat geç başlıyor, bazen hiç başlamıyor. Uzun video ve Shorts için günlük başlama şansı 5'ten 8'e çıkarıldı. O günün videosu zaten yapılmışsa iş birkaç saniyede kapanıyor.
- **Oynatma listesi 409 hatası:** YouTube bazen "zaten ekli" ya da "meşgul" diyor. Artık video listede mi diye bakılıyor; değilse tekrar deneniyor.
- **Gemini probu:** Actions sekmesinde "Gemini probe" elle çalıştırılabilir; anahtarın hangi modelleri kullanabildiğini gösterir.

## 18 Aralık öğleden sonra
- **Sonda kesilen ses:** Ses seviyesini ayarlayan filtre son ~3 saniyeyi bekletiyordu, kayıt ise görüntü bitince duruyordu. Bu yüzden her videonun son 2,9 saniyesi sessiz kalıyordu ve Shorts'ların son cümlesi hiç duyulmuyordu. Düzeltildi. Son kalite kontrolü, sesi görüntüden önce biten bir videoyu artık yüklemiyor.
- **Kollar:** Yürürken kollar yana açılıp karnın önünden geçiyordu, konuşurken kol dümdüz yere doğru sallanıyordu. Artık yürürken kollar yanda duruyor, konuşurken dirsek bükülüp el öne kalkıyor. Sunma hareketinde el göğüs hizasında. Uzanan kolun ucu artık resmin kenarından kesilmiyor.
- **Efsane avcısı (yeni kapı):** Ünlü iş efsaneleri yayına giremiyor; cümle doğrusuyla değiştiriliyor ya da siliniyor. Örnekler: "Noel Baba'yı Coca-Cola kırmızı yaptı", Pepsi'nin Çin sloganı, Chevy Nova, "640K yeter", "daha hızlı atlar", "Ford arabayı icat etti".
- **Tekrar yok (yeni kapı):** Aynı cümle iki kez söylenemiyor.
- **Hikaye açısı:** Hazır listeden gelen bir hikayede günün açısı tutmuyorsa (Coca-Cola için "neredeyse batan şirket" gibi) hikayenin kendi açısı kullanılıyor.
- **Takılı kalan video:** Yükleme bitip sonraki adımlar yarıda kalırsa video "liste dışı" kalıyordu. Günlük kontrol artık böyle bir videoyu bulup herkese açık yapıyor. Senin elle gizlediğin videolara dokunmuyor.

## Sonraki adım (karar: 18 Aralık)
- **Fragman Shorts'u (sonraya bırakıldı):** Uzun video günü TR 17:00-18:00 civarında uzun videoyu tanıtan bir Shorts çıkacak ("devamı bu akşam uzun videoda"). Günde iki video daha fazla API kotası istediği için bu adım, gelir açılıp ücretli API anahtarları alınınca yapılacak.
- **Kapak ve başlık:** Kapaktaki yazı artık başlığın tekrarı olamıyor; tekrar ederse ikinci seçenek kullanılıyor. Başlıkta "phenomenon", "strategy", "cost-cut" gibi soyut iş kelimeleri puan kaybettiriyor; sade kelimeli başlık seçiliyor.

## 19 Aralık
- **Shorts kapağı:** YouTube 23 Kasım 2026'dan beri her kanalın Shorts'a özel kapak koymasına izin veriyor. Kapak bu tarihten beri API ile de ayarlanabiliyor. Artık her Shorts için dikey (1080x1920) bir kapak çiziliyor: marka etiketi, 2-5 kelimelik büyük yazı, yakın plan karakter. Önemli her şey ana sayfanın gösterdiği orta 4:5 alanda. Kapak yüklenemezse video yine yayına çıkıyor.
- **Bildirim saatleri:** Telefona gelen bildirimdeki yayın saati düzeltildi: uzun video 22:00, Shorts 21:00 (TR).
- **Rudolph videosu:** Yedek kapak, yanlış yazılı yapay zeka resmi ("Montgomey Ward") yerine düzeltilmiş kapakla değiştirildi.

## 19 Aralık öğleden sonra: Tamir atölyesi (workshop.py)
Video render edildikten sonra ve müdür karar vermeden önce artık bir "şirket içi atölye" çalışıyor:
- **Çalışanlar (ustalar):** Her biri tek bir şeye bakıyor; güvenli bir tamiri varsa kendisi yapıyor. Tamirlerde yalnızca ses ya da yazılar yeniden yazılıyor, görüntüye dokunulmuyor.
  - Ses: ses ve görüntünün aynı uzunlukta olması, ses seviyesi (-14 LUFS civarı), anlatımda uzun sessizlik.
  - Görüntü: siyah kareler, donan görüntü, hızlı yanıp sönme (ışığa duyarlı izleyiciler için güvenlik).
  - Görseller: "Tabela ustası" yapay zekanın resimlere yanlış yazdığı yazıları (OCR ile) bulup bulanıklaştırıyor.
  - Paket: başlık (uzunluk, garip karakterler), etiketler (YouTube'un 500 karakter sınırı), açıklama, kapak.
- **Müdür yardımcıları:** Her bölümün sonucunu tek satırda topluyor: Ses, Görüntü, Görseller, Paket.
- **Genel müdür (studio.py):** Bu raporları diğer kontrollerle birlikte okuyor; onaylıyor ya da bekletiyor.
- Tamir edilemeyen ciddi bir kusur (örneğin ortada 1,5 saniyeden uzun siyah ekran) olursa video yeniden yapılıyor.
- Atölyenin kendi hatası videoyu asla durdurmuyor.
- **Yayın saati:** Pazar günleri uzun video TR 18:00'de çıkıyor (New York 10:00, Londra 15:00); 2026 araştırmalarına göre haftanın en güçlü uzun video saati bu. Diğer günler uzun video 22:00, Shorts 21:00.

## 19 Aralık akşam: Toplantı odası ve hata analisti
- **Toplantı odası (meeting.py):** Her videonun başlık adaylarını 8 "çalışan" oyluyor. Bunlar: ABD izleyicisi, İngiltere/AB izleyicisi, merak editörü, sadelik editörü, doğruluk sorumlusu, politika sorumlusu, kapak tasarımcısı ve arama analisti. Doğruluk ve politika sorumluları veto edebiliyor; vetolu başlık seçilmiyor. Oylar kodla sayılıyor. Bir başlığın mevcut seçimin yerine geçmesi için ortalamada en az 1 puan önde olması gerekiyor. Toplantı yapılamazsa eski seçim kalıyor.
- **Hata analisti (analyst.py):** Her hafta kanalın kendi rakamlarına bakıp ders çıkarıyor. Örnek: "Başlığında sayı olan Shorts 2 kat fazla izlendi." Bir ders ancak her iki grupta en az 3 video varsa yazılıyor. Dersler lessons.json dosyasına yazılıyor, toplantı odası oylamadan önce bunları okuyor. Analist atölyenin geçmişine de bakıp tekrar eden kusurları haftalık rapora ekliyor.
- **ÖNEMLİ - YouTube kuralı değişiyor:** 1 Şubat 2027'den itibaren yeni başvurularda reklam geliri için 1.000 abone + 8.000 izlenme saati (ya da 90 günde 20 milyon Shorts izlenmesi) gerekiyor. Haftalık rapor bu yeni hedefi gösteriyor.
- **ÖNEMLİ - Yaş:** AdSense hesabı açmak için 18 yaş gerekiyor. 18 yaşından küçükler, para kazanmayı ancak ebeveyninin (anne/baba) onaylı AdSense hesabını kanala bağlayarak açabiliyor.

## 20 Aralık: YouTube Studio trendleri
- Studio > Trendler sekmesindeki aramalar (API bu sekmeyi okuyamadığı için elle eklendi): "blockbuster late fees stories", "self publishing children's books", "business success stories and entrepreneurs", "millionaire stories".
- Bu aramalara uyan hikayeler 15 Şubat 2027'ye kadar öne alınıyor (Noel hikayelerinden sonra): Blockbuster'ın gecikme ücretleri, Beatrix Potter'ın Peter Rabbit'i kendi bastırması, Spanx, Airbnb'nin mısır gevreği kutuları, Dollar Shave Club. Hikaye avcısına da bu aramalar söyleniyor.
- Trend bir aramaya uyan farklı bir hikaye, aynı markayı daha erken (45 yerine 10 video sonra) kullanabiliyor. Konu tekrar kontrolü aynen geçerli.
- Efsane avcısına Netflix'in "40 dolarlık Apollo 13 gecikme ücreti" hikayesi eklendi. Bu hikaye gerçek diye anlatılamıyor; ancak "Hastings böyle anlatır" diye aktarılabiliyor.
- Studio'da yeni trendler görürsen ekran görüntüsünü bana gönder; listeyi güncellerim.

## 20 Aralık: YouTube trend izleyici (yt_trends.py)
- Günlük sağlık kontrolü YouTube'da 3 arama yapıyor: ABD'de "business story" ve "why the company failed", İngiltere'de "brand history". Son 7 günün en çok izlenen iş hikayesi videolarında geçen ünlü markaları izlenme sayılarıyla yt_trends.json dosyasına yazıyor.
- Hikaye avcısına "bu hafta bu markalar izleniyor" deniyor; trend olan videoların başlıkları da "kopyalama, farklı bir gerçek hikaye bul" notuyla veriliyor. Bu markalarla ilgili hazır hikayeler (konu tekrar etmiyorsa) öne alınıyor.
- Maliyet: günlük YouTube kotasının yaklaşık %3'ü. İnternet ya da bağlantı sorunu olursa o gün trend olmadan devam ediliyor. 4 günden eski veri kullanılmıyor.
- Studio'nun Trendler sekmesi API'de yok; oradaki aramalar story_seeds.py içindeki TRENDING listesine elle ekleniyor.

## 22 Aralık 2026: büyük geliştirme

**Bulunan gerçek hatalar (düzeltildi):**
- Göz kırpma ve bakış saati sahne değişince sıfırlanmıyordu: karakter ilk sahneden sonra gözü kapalı konuşuyordu (`rig.Puppet`).
- Toplantı odası 19 Aralık'tan beri hiç oy kullanmamış: `ask()` ikinci parametresiz çağrılıyordu (`meeting.py`). Testler artık gerçek imzayı kullanıyor.
- Yanaklar yarı saydamdı, arkadaki duvar görünüyordu.
- "Boardroom Tales ..." başlığın başına yapışabiliyordu: `upload.strip_channel`, `rescue.heal_titles` her gün temizler.
- Çeviride "Elf" Almancada geyik (Elch), Furby'nin baykuşu Portekizcede karga olmuştu: `agents._proofread` ikinci kez okur, onaylamadığı dili atar.
- "CCA and B", "Tiger Electronics" gibi kimsenin bilmediği şirket adları kapakta yazıyordu: `agents.famous_name` insanların bildiği adı seçer (Furby, The Elf on the Shelf).
- Söylenmeyen veya anlamsız sayaç ("1", 0,45'ten sayarak) ekrana gelebiliyordu: `agents.check_counters`.

**Yeni:**
- `depth3d.py`: arka planın derinliğini küçük bir yapay zeka (MiDaS, 66 MB, ücretsiz) ölçer, kamera sahnenin içinde gezer. Model `models` adlı GitHub sürümünde yedekli: O SÜRÜMÜ SİLME. OpenCV/model yoksa eski kamera çalışır.
- `scene.safe_scene` / `safe_chart`: çizilemeyen sahne önce sade, olmazsa tek resimle yapılır; video asla kaybolmaz.
- `covers.py` (Kapak odası): kısa, doğru ama şaşırtıcı kapak sözleri + her gün başka renk dünyası.
- Kapılar 10'dan 14'e çıktı: 9 FILLER (video hakkında boş laf), 10 WORN (aynı sayı/kelime bıktırmasın), 11 WORDS (riskli/zor kelimeler), 12 SOURCE (her cümle kaynakla karşılaştırılır; uydurma kişi, yer, tepki silinir).
- Güçlü yazar model günlük hakkını doldurursa sıra: Gemini, OpenRouter, en son küçük Groq modeli. Küçük model uzun video yazmaz; onun yerine depodaki hazır Shorts kullanılır (`llm.call_small`).
- Prova: `tests/probe_trigger.txt` değişince gerçek yapay zekalarla sadece metin provası çalışır (günlük Groq hakkının üçte birini harcar, sık yapma).
- Atölyeye Render ustası ve Altyazı ustası eklendi. Konuşma biraz yavaşladı, uzun video altyazısı büyüdü.
- `title_fixes.json`: elle düzeltilecek başlık/kapak/çeviri; `rescue.py` bir kez uygular.

## 22 Aralık 2026 gece: senaryo kütüphanesi ve sözle eşleşen nesneler

- **Senaryo kütüphanesi (`library/`, `library.py`):** elle yazılmış, kaynaklarından doğrulanmış hikâyeler. Otomasyon her gün önce buradan alır (uzun: `L..`, Short: `S..`), raf bitince yapay zekâ yazarları kendiliğinden devam eder. Bu videolar yazar yapay zekâların günlük hakkını hiç harcamaz. Noel hikâyesi yalnızca 10-25 Aralık arasında kullanılır. Üç kez hata veren dosya atlanır (`library_tries.json`). Yeni hikâye eklemek: `library/OKU.md`.
- **Nesneler (`objects.py`):** anlatıcı "console" deyince ekranda konsol belirir. 75 çizim kodla yapılıyor (yapay zekâ görseli harcamaz). Yapay zekâ senaryolarında kelimeleri kod kendisi bulur; aynı nesne bir videoda en çok 3 kez çıkar, yüzün üstüne gelmez.
- **Yüzler:** mutlu karakterlerin düz kaşları kızgın gibi duruyordu; artık kavisli kaş ve gülen ağız var.
- **Kapaklar:** hikâyenin nesnesi karakterin önünde duruyor; yüz ifadesi o kapağın sözüne göre seçiliyor (`covers.face_for`); marka adı kapakta iki kez yazmıyor.
- **Tempo:** uzun videonun ilk 40 saniyesinde kamera 2,7 saniyede bir değişiyor; bölüm kartı 1,3 saniye.
- **Arşivci (`agents.deepen`):** uzun videolarda Wikipedia makalesinin tamamı okunur, 13 yerine ~30 doğrulanmış bilgi toplanır; 16'dan az bilgisi olan hikâye uzun video yapılmaz.
- **Bağımsız hakem (`llm.ask_judge`):** kaynak kontrolünü önce Gemini yapar (yazan model kendi uydurmasını zor görür). Hakeme her cümlenin ait olduğu paragraf gösterilir (`gates.evidence`).
- **Arama masası (`search_desk.py`):** insanların YouTube'a yazdığı aramaları etikete ve başlık yazarına verir. Cevap gelmezse hiçbir şey durmaz.
- Başarısız bir denemeden sonra konu "kullanıldı" sayılmaz (`git checkout -- topics.json produced.json`).
- Prova: `tests/dryrun_trigger.txt` içine `long images=3` yazılırsa tam prova az görselle yapılır, yayınlanmaz.

## 23 Aralık 2026: Yazar odası (`room.py`) - otomasyon artık kendi senaryosunu usta gibi yazıyor

Eskiden orta güçte tek bir model bölüm bölüm yazıyor, altı ajan üstünden geçiyordu. Artık:

1. **Hikâye seçici + arşivci** hikâyeyi ve makalenin TAMAMINI bulur; yazarlar makaleyi baştan sona okur.
2. **Üç farklı yapay zekâ** (GLM, Gemini, Nemotron...) aynı anda aynı hikâyeyi baştan sona yazar. Örnek olarak kanalın en iyi senaryolarını ("bu bilgilerden bu hikâye çıktı") görürler.
3. **Kulak (`ear.py`)** kodla ölçer: cümle uzunluğu, ağır kelime, sayı, klişe, telgraf gibi yazma. Eski senaryolar 100 üzerinden 12 alıyordu, yenileri 85+ alıyor. 60'ın altı depoya giremez.
4. **Okuma provası:** yazmayan bir yapay zekâ sıkılmış bir izleyici gibi okur, en iyisini seçer, zayıf sahneleri söyler. Yazar yalnızca onları düzeltir. Yeni hali eskisinden iyi değilse GERİ ALINIR.
5. **Açılış yarışması:** ilk sahne için 10 aday; iki oylamayı da kazanan kullanılır.
6. **Doğruluk hakemi:** her cümleyi makaleyle karşılaştırır.
7. **Bitirme sınavı:** kanalın en iyi videosuyla kör karşılaştırma. Geçemeyen senaryo çekilmez.
8. **Yönetmen:** mekân, yüz ifadesi, nesne ve şaka anlarını seçer (kelimelere dokunamaz).

- **Akşam vardiyası (`bank.yml`, her gün 5 kez):** önümüzdeki günlerin senaryolarını önceden yazar; hedef 8 uzun + 8 Short yedek (iki haftadan fazla). Sabah üretimi depodaki EN İYİ senaryoyu alır. Sıra: mevsimlik raf -> akşam yazılan -> o an yazdır -> `library/` rafı -> eski yazarlar.
- **Oyuncu seçimi (`casting.py`, ayda bir):** ücretsiz modeller sürekli değişiyor. Her ay mevcut bütün modellere aynı iş verilir, en iyi yazanlar `writers.json` dosyasına yazılır. Kimsenin elle model değiştirmesi gerekmez.
- Prova: `tests/probe_trigger.txt` -> `write make short wiki=... brand=... name=... topic=...` (sonuç: `probe_script.txt`).
- `NO_ROOM=1` odayı kapatır (ikinci denemede otomatik kullanılır).

## 23 Aralık 2026 gecesi: ara çekimler, abone rozeti, durum sayfası

- **Durum sayfası (`DURUM.md`, `status_page.py`, `status.yml`):** abone, izlenme, son videolar, sıradaki yayınlar. Günde 6 kez yenilenir. Telefonda giriş yapmadan açılır: github.com/denizg0402-gif/video-factory/blob/main/DURUM.md
- **Ara çekim masası (`cutaway.py`):** anlatıcının kelimelerinden kendisi bulur ve 1-3 saniye tam ekran gösterir: para (büyüyen desteler), yüzde (dolan halka), sayı (dizilen dükkân / insan), yıl (kayan zaman çizgisi), eşya (düşer, adının önünde durur ya da sıra halinde geçer), çok kısa cümle (kelime kelime ekrana düşer; o sırada altyazı susar). Resim hakkı harcamaz. İki ara çekim arasında en az 7 sn (uzun) / 4 sn (Short). Aynı cümle ve aynı eşya bir videoda bir kez.
- **Abone rozeti (`badge.py`):** Short'ta bir kez (yarıdan sonra), uzun videoda iki kez; resim boşken çıkar.
- **İkinci sınav hakkı (`room.py`):** sınavda geride kalan senaryo, sınavı yapanın gerekçesiyle bir kez daha düzeltilir; daha iyi olmazsa eski hali geri gelir ve yine elenir.
- **Kendini koruma (`bank.py`, `casting.py`):** en iyi yazar model kaldırılırsa (404) hemen yeni oyuncu seçimi yapılır. En iyi yazar 4 vardiya üst üste meşgulse vardiya artık beklemez.
- "3M" şirket adı artık "3 million" diye okunmaz.
- Test: `tests/cutaway_test.py`.

## 24 Aralık 2026: 3D oyuncak stüdyosu
Short'lar artık 3D çizilebiliyor (Blender, GitHub'ın ücretsiz makinelerinde, model indirilmez, her şey kodla). Açma/kapama: `toy/settings.json`.
3D'de bir şey bozulursa o gün 2D video yayınlanır. Ayrıntılar, rakip ölçümleri ve prova yolu: `docs/RAKIPLER_VE_3D.md`.
