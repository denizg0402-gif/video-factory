# Boardroom Tales — yol haritası (5 Ocak 2027'ye kadar)

## Bitenler
- **Şirket yapısı** (studio.py): içerik, kalite, yapım, yayın ve analiz departmanları, en sonda genel müdür
  kararı (yayınla / beklet). Bildirimde Türkçe yönetim raporu.
- **İçerik ajanları**: hikaye avcısı, araştırmacı (Wikipedia), senarist, hikaye editörü, komedi yazarı,
  uzunluk editörü, izleyici tutma editörü.
- **Kalite ajanları**: doğruluk kontrolü, kaynak + web kontrolü, grafik denetçisi, yapımcı, standartlar editörü
  (yanıltıcı başlık), başlık/açıklama/etiket/kapak/süre denetçileri.
- **Yayın**: otomatik YouTube yükleme (yarıda kalırsa kaldığı yerden devam, asla iki kopya yok), 7 dilde
  başlık, oynatma listeleri, Shorts'tan uzun videoya bağlantı, 18:00 yayın.
- **Güvenilirlik**: yedek senaryo deposu, uzun video olmazsa Short, yapay zeka modeli değişimine uyum,
  günlük sağlık kontrolü, 100'den fazla otomatik test.
- **Analiz**: günlük istatistik, pazartesi raporu, hangi hikaye türünün izlendiğini öğrenme.

- **9 Aralık akşamı eklenenler**: kanca doktoru (ilk cümle), gündem takibi (Wikipedia), koddan üretilen
  pizzicato müzik + büyük sayılarda vurgu sesi, espri sonrası duraksama (deadpan), Shorts'ta kusursuz döngü,
  marka renklerinde karakterler, ses servisi çökse bile tek sesli video, yükleme sırasında kopmalara dayanıklılık.

## Aşama A — yayından önce (10-16 Aralık)
- [x] Uzun video + Short gerçek deneme üretimi, tüm yeni ajanlarla (12-13 Aralık: 6 Short, 4 uzun video)
- [x] Bir uzun videonun harcadığı yapay zeka kotasını ölç (~75 bin Groq token, ~32 Cloudflare resmi; ikisi de yetiyor)
- [x] Bekletme eşiklerini deneme sonuçlarına göre ayarla (Shorts 95 sn'ye kadar, uzun 1080p)
- [x] Kapak ve ilk 5 saniyeyi deneme videolarından kare kare incele

- [ ] ÖNEMLİ: 16 Aralık 07:43'ten (Türkiye) sonraki 24 saatte gerçek yapay zeka denemesi YAPMA: ücretsiz
  Groq hakkı denemelerle bitiyor ve 17 Aralık sabahki ilk uzun video yazarsız kalabilir. Cloudflare resim hakkı
  da 24 saatlik kayan bir pencere gibi davranıyor: 15 Aralık'tan sonra deneme yapılırsa ilk video çizim
  arka planlarla çıkabilir.

## Aşama B — ilk hafta (17-24 Aralık)
- [ ] Her günün yönetim raporunu kontrol et, çıkan sorunları düzelt
- [ ] 21 Aralık pazartesi: ilk haftalık rapor
- [ ] İlk otomatik yüklemenin (17 Aralık) herkese açık planlandığını doğrula (2 Kasım 2026'dan beri kilit yok)

## Aşama C — veriye göre iyileştirme (25-31 Aralık)
- [ ] İzlenmesi yüksek/düşük videoların başlık ve kapaklarını karşılaştır, kuralları güncelle
- [ ] Hikaye türü öğrenmesini kontrol et (her tür için en az 2 ölçülmüş video gerekiyor)
- [ ] Görsel çeşitlilik: yeni setler, yeni karakter pozları, müzik çeşitliliği
- [x] 200 hikaye tohumu (aylarca uydurma hikaye riski yok) + Noel hikayeleri 10-31 Aralık

## Aşama D — teslim (1-5 Ocak)
- [x] Son tam kod taraması ve testler (13 Aralık; GitHub eylemleri Node 24, kütüphaneler sabitlendi)
- [x] BAKIM.md son hali: Claude olmadan nelere bakılacağı
- [ ] Sağlık kontrolü ve haftalık rapor dışında hiçbir şeyin elle yapılmasına gerek kalmaması

## Fikir deposu (karar bekleyenler)
- YouTube Analytics izni: gerçek izlenme süresi ve tıklama oranı (CTR). "YouTube connect" bir kez daha
  çalıştırılmalı; API denetimi bitene kadar beklemek daha güvenli.
- Sabitlenmiş yorum, bitiş ekranı, kapak A/B testi: YouTube API izin vermiyor, Studio'dan elle yapılır.
