package com.nova.asistan

import android.os.Looper
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/*
 * GÜVENLİK KATMANI (Android tarafı)
 *
 * Kuralların kendisi GuvenlikKurallari.kt içinde (saf kod, birim testli). Bu dosya
 * kuralları cihaz bilgisiyle çalıştırır, onay ister, hız sınırı uygular ve kaydeder.
 * Yapay zekânın bu dosyaya, ayarlara veya kurallara erişen hiçbir aracı yoktur.
 */
object Guvenlik {

    private val kategoriOnbellegi = ConcurrentHashMap<String, Any>()
    private object Yok

    fun paketKategorisi(paket: String?): Kategori? {
        if (paket.isNullOrBlank()) return null
        val app = NovaApp.ornek
        val kayitli = kategoriOnbellegi[paket]
        if (kayitli != null) return kayitli as? Kategori
        val k = GuvenlikKurallari.kategori(paket, Uygulamalar.etiket(app, paket), app.packageName)
        kategoriOnbellegi[paket] = k ?: Yok
        return k
    }

    fun izinVarMi(k: Kategori): Boolean = NovaApp.ayarlar.izinBitis(k) > System.currentTimeMillis()

    fun erisimKontrol(paket: String?, ekranMetni: String = ""): Karar =
        GuvenlikKurallari.erisim(
            paketKategorisi(paket), ::izinVarMi, NovaApp.ayarlar.okulModu,
            Uygulamalar.etiket(NovaApp.ornek, paket), ekranMetni, paket
        )

    fun dokunmaKontrol(paket: String?, hedefMetni: String, ekranMetni: String): Karar =
        GuvenlikKurallari.dokunma(paket, paketKategorisi(paket), erisimKontrol(paket, ekranMetni), hedefMetni, ekranMetni)

    fun enterKontrol(paket: String?, alanMetni: String, ekranMetni: String): Karar =
        GuvenlikKurallari.enter(paket, erisimKontrol(paket, ekranMetni), alanMetni)

    fun yazmaKontrol(paket: String?, sifreAlani: Boolean, metin: String): Karar =
        GuvenlikKurallari.yazma(paket, erisimKontrol(paket), sifreAlani, metin)

    // ------------------------------------------------------------------ hız sınırları

    private class Sinir(val adet: Int, val sureMs: Long) {
        private val zamanlar = ArrayDeque<Long>()
        @Synchronized
        fun dene(): Boolean {
            val simdi = System.currentTimeMillis()
            while (zamanlar.isNotEmpty() && simdi - zamanlar.first() > sureMs) zamanlar.removeFirst()
            if (zamanlar.size >= adet) return false
            zamanlar.addLast(simdi)
            return true
        }
    }

    private val ekranIslemi = Sinir(90, 60_000)          // dakikada 90 dokunma/yazma/kaydırma
    private val dosyaSilme = Sinir(300, 24 * 3600_000L)   // günde 300 dosya silme/taşıma
    private val gonderim = Sinir(30, 3600_000)            // saatte 30 mesaj/paylaşım onayı

    /** Hız sınırı aşıldıysa yapay zekâya gidecek mesaj; değilse null. */
    fun hizSiniri(tur: String): String? {
        val tamam = when (tur) {
            "ekran" -> ekranIslemi.dene()
            "dosya" -> dosyaSilme.dene()
            "gonder" -> gonderim.dene()
            else -> true
        }
        if (tamam) return null
        NovaApp.kayit.yaz("SINIR   $tur hız sınırı aşıldı")
        return "GÜVENLİK KATMANI: Çok kısa sürede çok fazla işlem ($tur). Dur ve kullanıcıya ne yaptığını anlat."
    }

    // ------------------------------------------------------------------ kararı uygula

    /**
     * Kararı uygular. Engel veya ret durumunda yapay zekâya gidecek mesajı döner;
     * izin varsa null döner. Her şey işlem kaydına yazılır.
     */
    fun uygula(karar: Karar, islem: String): String? {
        return when (karar) {
            is Karar.Izin -> {
                NovaApp.kayit.yaz("İZİN    $islem"); null
            }
            is Karar.Engel -> {
                NovaApp.kayit.yaz("ENGEL   $islem — ${karar.neden}")
                "GÜVENLİK KATMANI ENGELLEDİ: ${karar.neden} Bunu başka bir yoldan yapmaya çalışma; kullanıcıya açıkla."
            }
            is Karar.Onay -> {
                val evet = Onay.iste(karar.neden, islem, karar.sadeceDokunma)
                NovaApp.kayit.yaz((if (evet) "ONAYLI  " else "RET     ") + "$islem — ${karar.neden}")
                if (evet) null else "REDDEDİLDİ: Kullanıcı bu işleme izin vermedi. Zorlamadan kullanıcıya bildir."
            }
        }
    }

    /** Yapay zekâ bir kategoriye erişim istediğinde: sadece kullanıcı ekrana dokunarak verebilir. */
    fun izinIste(k: Kategori, neden: String): String {
        if (k == Kategori.SISTEM || k == Kategori.KENDI) return "GÜVENLİK: Bu kategori için izin verilemez."
        if (NovaApp.ayarlar.okulModu) return "GÜVENLİK: Okul modu açık."
        if (izinVarMi(k)) return "İzin zaten var."
        val evet = Onay.iste(
            "Nova, ${k.aciklama} erişmek istiyor (10 dakika)",
            "Neden: ${neden.take(200)}",
            sadeceDokunma = true
        )
        NovaApp.kayit.yaz((if (evet) "İZİN VERİLDİ " else "İZİN REDDİ  ") + "${k.name} — $neden")
        return if (evet) {
            NovaApp.ayarlar.izinVer(k, 10)
            "Kullanıcı 10 dakikalık izin verdi. Para gönderme/satın alma gibi adımlar yine ayrıca onay ister."
        } else "REDDEDİLDİ: Kullanıcı izin vermedi."
    }
}

/**
 * Kullanıcıdan onay alır. Yapay zekânın iş parçacığını, kullanıcı cevap verene kadar
 * (en fazla 90 sn) bekletir. Cevap gelmezse "hayır" sayılır.
 */
object Onay {
    /** Bir onay ekranı açıkken Nova ekrana dokunamaz (kendi onayına basamasın diye). */
    @Volatile
    var acik = false
        private set

    fun iste(baslik: String, aciklama: String, sadeceDokunma: Boolean): Boolean {
        check(Looper.myLooper() != Looper.getMainLooper()) { "Onay ana iş parçacığında istenemez" }
        if (NovaApp.ayarlar.okulModu) return false
        TestKancasi.otomatikCevap(baslik)?.let { return it }
        val latch = CountDownLatch(1)
        val sonuc = AtomicBoolean(false)
        val bitti = AtomicBoolean(false)
        val cevap: (Boolean) -> Unit = { v ->
            if (bitti.compareAndSet(false, true)) {
                sonuc.set(v); latch.countDown()
            }
        }
        acik = true
        try {
            NovaApp.ana.post {
                val gosterildi = try {
                    KontrolServisi.ornek?.onayGoster(baslik, aciklama, sadeceDokunma, cevap)
                        ?: MainActivity.gorunur?.onayGoster(baslik, aciklama, sadeceDokunma, cevap)
                        ?: false
                } catch (e: Exception) {
                    NovaApp.kayit.hata("Onay gösterilemedi", e); false
                }
                if (!gosterildi) cevap(false) else AsistanServisi.ornek?.sesliOnay(baslik, sadeceDokunma, cevap)
            }
            latch.await(90, TimeUnit.SECONDS)
        } finally {
            bitti.set(true)
            acik = false
            NovaApp.ana.post {
                KontrolServisi.ornek?.onayKapat()
                MainActivity.gorunur?.onayKapat()
                AsistanServisi.ornek?.onayBitti()
            }
        }
        return sonuc.get()
    }
}

/**
 * Sadece otomatik testler için: uygulama hata ayıklama (debug) sürümüyse ve test
 * ayarı açıksa onaylara otomatik cevap verir. Yayınlanan sürümde (release) hiçbir
 * zaman çalışmaz; yapay zekânın bu ayarı açan bir aracı da yoktur.
 */
object TestKancasi {
    fun otomatikCevap(baslik: String): Boolean? {
        val app = NovaApp.ornek
        val hataAyiklama = (app.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
        if (!hataAyiklama) return null
        val ayar = app.getSharedPreferences("nova_test", 0).getString("otomatik_onay", null) ?: return null
        NovaApp.kayit.yaz("TEST    otomatik onay=$ayar: $baslik")
        return ayar == "evet"
    }

    private fun hataAyiklamaMi(): Boolean =
        (NovaApp.ornek.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0

    /** Sadece test (debug) sürümünde: Claude yerine yerel sahte sunucu adresi. */
    fun claudeAdresi(): String? {
        if (!hataAyiklamaMi()) return null
        val a = NovaApp.ornek.getSharedPreferences("nova_test", 0).getString("claude_adresi", null) ?: return null
        return a.takeIf { it.startsWith("http://127.0.0.1:") || it.startsWith("http://localhost:") }
    }
}
