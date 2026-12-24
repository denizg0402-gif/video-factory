# Rakipler ve 3D planı (24 Aralık 2026)

## Ölçülen rakipler (Short / dikey)
| Kanal | Abone | Uzunluk | Çekim değişimi | Konuşma hızı | Açılış |
|---|---|---|---|---|---|
| Zack D. Films (3D) | ~29,9 M YouTube | ~35 sn | 2,5 sn'de bir | ~168 kelime/dk | hikâyenin ortasından başlar; ilk kesme 1,5-2,0 sn |
| Low Poly Shorts (3D) | 1,2 M | ~44 sn | 2,45 sn | ~213 | görsel şok |
| Infographics Show (2D, TikTok) | 1,7 M | ~34 sn | 3 sn | ~205 | tabu / şok |
| Kurzgesagt (2D, TikTok) | 2,1 M | ~71 sn | 3,5 sn | ~159 | soru |

Kaynak: reelpantry.com (kanal başına 8 TikTok videosu, küçük örnek), vidIQ, air.io. Zack 4-5 Short/gün, dışarıdan 3D animatörlerle.
Benzerlerinden His Story 6,75 M'ye çıktı; konu olarak iş/marka hikâyesi 3D'de daha boş görünüyor (kesin ölçüm değil).

**Alınacak ders (kopya değil):** her cümle EKRANDA OYNANIR, karakter konuşan kafa değildir; tek video tek fikir; ilk kesme 2 saniyeden önce; 35-45 sn.

## Derin analiz (24 Aralık 2026)
**Zack'in iş/marka videoları (uzun, 3D, 5-6,5 dk; outlierkit.com, tubeai.app, Aralık 2026):**
| Video | İzlenme |
|---|---|
| The Pepsi Contest That Killed 5 People | 12-13 M |
| Toyota's $2,300,000,000 Mistake | 10-11 M |
| The Disturbing Story Behind The Starbucks Logo | 4,8 M |
| The Flamin' Hot Lie (explained) | 4,3 M |
| The Buc-ee's Empire (yalnız bir bölgede bilinen marka) | 1,2 M |

En çok izlenen 10 videosunun 4'ü bizim konumuz. Yani soru "Zack mi, biz mi" değil: **onun anlatımı (her cümle oynanır) + bizim konumuz** en güçlü birleşim.
Kazanan kalıp: dünyanın tanıdığı marka + tek hata + büyük sonuç. "Empire" ve bölgesel marka 5-10 kat az izlendi.

**3D uzun videonun kanıtı: fern** (belgesel, Blender tarzı 3D, yüzsüz): 2023'te ilk 1.000 abone, 2024'te 1 M, 2026'da 5,7 M; 148 video, video başına ~4-5 M izlenme, ~21 dk, Short yok (socialblade, vidanalyze).
**3D Short'un kanıtı: Low Poly Shorts:** Haziran 2025'te açıldı, 94 videoyla 1,3 M abone, 869 M izlenme (video başına ~9 M).
**Zack'in 253 M izlenen 31 saniyelik Short'u:** tek soru; ilk cümle soruyu söyler; cevap gelince video BİTER; başlık birkaç kelimelik kanca (danielrusnok.substack.com). Kişi başı ~1,4 izleme.
Bu sayılar büyük ekiplerin; bizimki aynı olacak demek değildir. Ama iki biçimin de 3D ile büyüdüğünü gösterir.

**Short süresi:** OverseerOS (16.537 Short): 16-30 sn ortanca 36.970, 31-45 sn 22.947, 46-60 sn 20.938 izlenme; ama aynı kanal içinde fark yalnız 1,09 kat (sebep değil, birliktelik).
Kendi tarzımızdaki en çok izlenen 15 Short 56-66 sn idi. Karar: 165-185 kelimeden 140-165 kelimeye (yaklaşık 48-55 sn).
**İzlenme oranı:** ortanca Short ~%45 izleniyor, en iyi %10'luk dilim ~%91 (quso.ai, 508 bin gönderi); vidIQ kendi ortalaması %73,6.
**Yapı:** soru/kanca -> her adım GÖSTERİLİR -> dönüş. İlk kesme 1,5-2,0 sn.
**Kural (YouTube):** şablon gibi tekrarlanan içerik para kazanmaz; gerçek hikâye ve çeşitlilikle yapay zekâ araçları serbest. Bu yüzden her videoda farklı yer, oyun, renk, kişi.

**Otomasyona işlenenler:** `agents.SCOUT_RULES` (stakes puanı), `agents.TITLE_FRAMES` (iki kalıp), `learn.PRIOR` (hata / ters giden plan / tuhaf ayrıntı daha sık; kendi verimiz gelince o geçerli),
`room.SIZE` (kısa Short), `storyboard.py` + `toy/acts.py` (her cümle bir oyun).

## 3D stüdyo nasıl çalışıyor (`toy/`, `toyplan.py`, `storyboard.py`, `toyfilm.py`)
1. `main.py` her zaman önce 2D videoyu yapar. `toy/settings.json` "short": true ise `toyfilm.prepare` çalışır.
2. `storyboard.py`: bir yapay zekâ her cümle için oyun seçer (ver, al, damga, çekiç, yolculuk, düşünce balonu, dev-küçük ...). Kod her satırı denetler; cevap yoksa kurallar seçer.
3. `toyplan.py`: oyunları kelimelerin saniyesine yerleştirir (çekim ~2 sn), ses efektlerini ve abone rozetini yazar.
4. `shorts.yml` / draw: 18 makine resimleri aynı anda çizer (~15 dk). finish: eksik resimleri tamamlar, birleştirir, kalite kontrolünden geçirir, yükler.
5. Herhangi bir adım bozulursa o günün videosu 2D çıkar; yayın durmaz.
- **Uzun videolar** (`"long"` anahtarı): 720p çizilir, 1080p verilir; oyuncaklar stop-motion gibi iki resimde bir hareket eder (`toyplan.STEP`), kamera hareketi bitmiş resimde saniyede 24 kez yapılır (`toyfilm.glide`). Bölüm kartı, açık soru, iki kapak da 3D.
- **Makine yükü:** Short ~2 makine-saati, uzun video ~7-9 makine-saati (18 makineye bölünür). GitHub, açık depolarda standart makineleri ücretsiz verir; ama şartları "aşırı yük" ve "projeyle ilgisiz iş" istemez. Bu yüzden: gereksiz prova yapma, çözünürlük ve örnek sayısını artırma (`toyplan.SCALE`, `samples`). GitHub bir gün kısıtlarsa `settings.json` ile 3D kapatılır, 2D üretim çok daha hafiftir.
- Kapatmak: `toy/settings.json` içinde `"short": false`. Prova: `tests/dryrun3d_trigger.txt` -> `story=S01 images=0`. Tek tek oyun resmi: `tests/toy_trigger.txt` -> `peek`.

