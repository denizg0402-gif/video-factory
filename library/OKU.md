# Senaryo kütüphanesi

Elle yazılmış, kaynaklarından doğrulanmış hikâyeler. `L..` uzun video, `S..` Short. Otomasyon her gün önce buraya
bakar; raf boşalınca yapay zekâ yazarları kendiliğinden devreye girer. Kullanılan hikâye `topics.json` içindeki
`[wiki:...]` işaretinden tanınır, bir daha kullanılmaz. Üç kez hata veren dosya atlanır (`library_tries.json`).

Yeni hikâye eklemek: mevcut bir dosyayı örnek al, `python library.py` ile denetle (hiç `!` satırı kalmamalı).

- `season: 12-10..12-25` yalnızca o günlerde kullanılır, ama o günlerde sıranın başına geçer.
- `{console}console` = "console" kelimesi söylenirken ekranda konsol çizimi belirir (adlar: `objects.py`).
- `facts:` altında olmayan hiçbir sayı metinde geçemez; test bunu denetler.
- Uzun video 1290-1850 kelime (8 dakikadan uzun; ses dakikada ~170 kelime okur), Short 125-200 kelime.
