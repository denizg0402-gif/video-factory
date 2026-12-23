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

## 3D denemesi (`toy/`, `toy3d.yml`)
- Blender 4.5 LTS, Cycles, kendi karakterimiz (kodla çizilir, model indirilmez). 1080x1920, 8 örnek: kare başına 9-17 sn (makineye göre).
- 10 makine paralel: 5 saniyelik film 4,5 dakikada. 45 sn'lik Short ~20 makineyle ~15 dk; 8,5 dk'lık uzun video ~2-2,5 saat (hesap, daha denenmedi).
- Günlük yayına dokunmaz; tests/toy_trigger.txt değişince çalışır.

## Yapılacaklar (sıra)
1. 92 nesneyi 2D tariflerinden (`objects.O`) kalın oyuncak olarak 3D'ye çevirmek.
2. Karakter: şapkalar, kadın karakter, kalabalık; duygu ve poz tablosu (`rig.POSES` ile aynı adlar); ağız `rig.mouth_levels` ile.
3. 8-10 set (ofis, sokak, dükkân, fabrika, sahne, depo, ev, liman).
4. Sahne oyunları: sayı, para, dükkânlar, kalabalık, yıl, eşya düşmesi, el sıkışma, kısa cümle (şimdiki `cutaway.py` planı aynen kullanılır).
5. Üretim: hazırlık işi -> paralel çizim işleri -> birleştirme + kalite kontrol + yükleme. 3D bitmezse o günün videosu 2D çıkar (yayın hiç durmaz).
6. Önce Short'lar, izlenme 2D'den iyiyse uzun videolar.
