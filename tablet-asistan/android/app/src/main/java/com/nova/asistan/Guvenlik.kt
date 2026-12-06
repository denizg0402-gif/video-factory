package com.nova.asistan

import android.os.Looper
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/*
 * GÜVENLİK KATMANI
 *
 * Yapay zekânın istediği her işlem buradan geçer. Kararlar KODDA verilir; yapay zekâ
 * bunları değiştiremez, atlayamaz, kendine izin veremez.
 *
 *   Izin  -> işlem yapılır
 *   Onay  -> kullanıcıya sorulur (ekranda Evet/Hayır, sesli görüşmede "evet/hayır")
 *            sadeceDokunma=true ise SADECE ekrana dokunarak onaylanabilir (para, gizli bilgi)
 *   Engel -> asla yapılmaz
 */

enum class Kategori(val aciklama: String) {
    PARA("banka, ödeme ve kripto uygulamaları"),
    KISISEL("şifre, doğrulama ve kimlik uygulamaları"),
    SISTEM("sistem güvenliği"),
    KENDI("Nova'nın kendi ekranları"),
}

sealed class Karar {
    object Izin : Karar()
    data class Onay(val neden: String, val sadeceDokunma: Boolean = false) : Karar()
    data class Engel(val neden: String) : Karar()
}

object Guvenlik {

    // --- Para ---------------------------------------------------------------
    private val PARA_PAKETLERI = listOf(
        "com.garanti", "com.garantibbva", "com.ykb", "com.akbank", "com.ziraat", "tr.com.ziraat",
        "com.isbank", "com.vakifbank", "com.halkbank", "com.teb", "com.finansbank", "com.qnb",
        "com.ingbank", "com.ing.", "tr.com.hsbc", "com.hsbc", "com.denizbank", "com.kuveytturk",
        "com.albarakaturk", "com.enpara", "com.fibabanka", "com.odeabank", "com.sekerbank",
        "com.anadolubank", "com.alternatifbank", "com.burgan", "com.icbc", "com.papara",
        "com.ininal", "com.tosla", "com.paycell", "com.turkcell.paycell", "com.paypal",
        "com.google.android.apps.walletnfcrel", "com.google.android.apps.nbu.paisa",
        "com.samsung.android.spay", "com.samsung.android.samsungpay", "com.binance", "com.btcturk",
        "com.paribu", "com.coinbase", "com.bitlo", "com.okx", "com.bybit", "com.kraken",
        "com.revolut", "com.transferwise", "com.wise", "io.metamask", "com.wallet.crypto",
        "com.midas", "com.gedik", "com.isyatirim", "com.garantibbvayatirim", "com.colendi",
        "com.hadi", "com.param", "com.moka", "com.iyzico", "com.masterpass", "com.bkm",
    )
    private val PARA_IPUCLARI = listOf(
        "bank", "banka", "wallet", "cuzdan", "finans", "finance", "crypto", "kripto", "coin",
        "borsa", "invest", "yatirim", "payment", "odeme", "pay", "trading", "exchange",
    )

    // --- Kişisel / gizli -----------------------------------------------------
    private val KISISEL_PAKETLERI = listOf(
        "com.x8bit.bitwarden", "com.lastpass", "com.onepassword", "com.agilebits", "com.dashlane",
        "keepass", "com.kunzisoft", "org.keepassdx", "com.google.android.apps.authenticator2",
        "com.azure.authenticator", "com.authy", "com.twofasapp", "com.duosecurity", "org.fedorahosted.freeotp",
        "tr.gov.turkiye.edevlet", "tr.gov.saglik.enabiz", "com.samsung.android.samsungpass",
        "com.samsung.knox.securefolder", "com.samsung.android.authfw", "com.google.android.apps.passwords",
    )
    private val KISISEL_IPUCLARI = listOf(
        "authenticator", "password", "passwd", "sifre", "keepass", "vault", "otp", "2fa",
        "edevlet", "securefolder", "biometric",
    )

    // --- Sistem: asla dokunulmaz ------------------------------------------------
    private val SISTEM_PAKETLERI = setOf(
        "com.google.android.packageinstaller", "com.android.packageinstaller",
        "com.samsung.android.packageinstaller", "com.android.managedprovisioning",
        "com.google.android.apps.work.clouddpc", "com.android.certinstaller",
        "com.miui.securitycenter", "com.coloros.safecenter", "com.huawei.systemmanager",
    )
    private val AYAR_PAKETLERI = setOf("com.android.settings", "com.samsung.android.app.settings")

    // Ayarlarda girilemeyecek bölümler
    private val AYAR_YASAK = Regex(
        "(?iU)(ekran kilidi|kilit ekranı|erişilebilirlik|geliştirici|cihaz yönetici|yönetici uygulama|" +
            "fabrika|sıfırla|hesaplar|hesap ekle|şifre|parola|biyometri|parmak izi|yüz tanıma|güvenlik|" +
            "gizlilik|bilinmeyen uygulama|özel uygulama erişimi|kısıtlı ayar|kullanıcılar|kurtarma|" +
            "screen lock|lock screen|accessibility|developer|device admin|factory|reset|accounts|" +
            "password|biometric|fingerprint|face unlock|security|privacy|unknown apps|special app access|" +
            "restricted settings|users|google play protect|play koruma|uygulama bilgisi|app info|nova)"
    )

    // Onay gerektiren düğmeler (mesaj, paylaşım, silme, izin verme...)
    private val TEHLIKELI = Regex(
        "(?iU)\\b(gönder|send|yolla|ilet|forward|paylaş|share|yayınla|yayımla|publish|post|tweet|yükle|upload|" +
            "sil|delete|kaldır|remove|uninstall|temizle|clear|sıfırla|reset|biçimlendir|format|" +
            "çıkış yap|oturumu kapat|log ?out|sign ?out|engelle|block|şikayet|report|" +
            "kabul et|accept|onayla|confirm|izin ver|allow|yükle ve aç|install|abone ol|subscribe|" +
            "sesli arama|görüntülü arama|call|arama yap)\\b"
    )

    // Para hareketi: SADECE dokunarak onaylanabilir
    private val PARA_KELIMELERI = Regex(
        "(?iU)\\b(satın al|satin al|buy|öde|ödeme yap|pay|sipariş ver|siparişi tamamla|order|place order|checkout|" +
            "sepete ekle|add to cart|bağış|donate|transfer|havale|eft|para gönder|send money|" +
            "abone ol ve öde|subscription|kirala|rent|deneme sürümünü başlat|start trial)\\b"
    )
    private val FIYAT = Regex("(?iU)(\\d+([.,]\\d+)?\\s?(₺|\\$|€|tl\\b|try\\b|usd\\b|eur\\b))|((₺|\\$|€)\\s?\\d)")

    private val etiketOnbellegi = java.util.concurrent.ConcurrentHashMap<String, Kategori?>()

    fun paketKategorisi(paket: String?): Kategori? {
        if (paket.isNullOrBlank()) return null
        if (paket == NovaApp.ornek.packageName) return Kategori.KENDI
        if (paket in SISTEM_PAKETLERI) return Kategori.SISTEM
        etiketOnbellegi[paket]?.let { return it }
        val kucuk = paket.lowercase()
        val etiket = Uygulamalar.etiket(NovaApp.ornek, paket).lowercase(NovaApp.TR)
            .replace('ı', 'i').replace('ş', 's').replace('ğ', 'g').replace('ü', 'u').replace('ö', 'o').replace('ç', 'c')
        val bolumler = kucuk.split('.')
        val sonuc = when {
            KISISEL_PAKETLERI.any { kucuk.startsWith(it) || kucuk.contains(it) } -> Kategori.KISISEL
            PARA_PAKETLERI.any { kucuk.startsWith(it) } -> Kategori.PARA
            KISISEL_IPUCLARI.any { ip -> bolumler.any { it.contains(ip) } || etiket.contains(ip) } -> Kategori.KISISEL
            PARA_IPUCLARI.any { ip -> bolumler.drop(1).any { it.contains(ip) } } -> Kategori.PARA
            Regex("\\b(bank|banka|bankasi|mobil sube|cuzdan|wallet|kripto|crypto)\\b").containsMatchIn(etiket) -> Kategori.PARA
            else -> null
        }
        if (sonuc != null) etiketOnbellegi[paket] = sonuc
        return sonuc
    }

    fun izinVarMi(k: Kategori): Boolean = NovaApp.ayarlar.izinBitis(k) > System.currentTimeMillis()

    /** Bir uygulamanın ekranını okumak / onunla etkileşmek serbest mi? */
    fun erisimKontrol(paket: String?): Karar {
        if (NovaApp.ayarlar.okulModu) return Karar.Engel("Okul modu açık.")
        return when (val k = paketKategorisi(paket)) {
            Kategori.KENDI -> Karar.Engel("Nova kendi ekranlarını ve ayarlarını yönetemez (güvenlik kuralı).")
            Kategori.SISTEM -> Karar.Engel("Bu bir sistem güvenlik ekranı; Nova buna dokunamaz.")
            Kategori.PARA, Kategori.KISISEL ->
                if (izinVarMi(k)) Karar.Izin
                else Karar.Engel(
                    "Bu ${k.aciklama} kategorisinde (${Uygulamalar.etiket(NovaApp.ornek, paket)}). Kullanıcı izin " +
                        "vermeden ekranı okunamaz ve kullanılamaz. Kullanıcı açıkça istediyse izin_iste aracıyla izin iste."
                )
            null -> Karar.Izin
        }
    }

    fun dokunmaKontrol(paket: String?, hedefMetni: String, ekranMetni: String): Karar {
        val erisim = erisimKontrol(paket)
        if (erisim !is Karar.Izin) return erisim
        val hedef = hedefMetni.replace('_', ' ').trim()
        val kisa = hedef.take(60)
        if (paket in AYAR_PAKETLERI) {
            if (AYAR_YASAK.containsMatchIn(hedef)) {
                return Karar.Engel("Ayarlarda güvenlik/hesap/sıfırlama bölümleri Nova'ya kapalı (\"$kisa\").")
            }
            if (Regex("(?iU)(ekran kilidi türü|fabrika verilerine|geliştirici seçenekleri|erişilebilirlik hizmetleri|" +
                    "cihaz yöneticisi uygulamaları|screen lock type|factory data reset|developer options)")
                    .containsMatchIn(ekranMetni)
            ) {
                return Karar.Engel("Bu ayar sayfası güvenlik ayarlarına ait; Nova burada işlem yapamaz.")
            }
        }
        if (PARA_KELIMELERI.containsMatchIn(hedef) || FIYAT.containsMatchIn(hedef)) {
            return Karar.Onay("Para harcayabilecek bir düğme: \"$kisa\"", sadeceDokunma = true)
        }
        val kat = paketKategorisi(paket)
        if (kat == Kategori.PARA || kat == Kategori.KISISEL) {
            return Karar.Onay("${kat.aciklama} içinde bir dokunma: \"$kisa\"", sadeceDokunma = true)
        }
        if (TEHLIKELI.containsMatchIn(hedef)) {
            return Karar.Onay("\"$kisa\" düğmesine basılacak")
        }
        if (paket in AYAR_PAKETLERI) return Karar.Onay("Ayarlarda \"$kisa\" seçeneğine dokunulacak")
        return Karar.Izin
    }

    fun yazmaKontrol(paket: String?, sifreAlani: Boolean, metin: String): Karar {
        val erisim = erisimKontrol(paket)
        if (erisim !is Karar.Izin) return erisim
        if (sifreAlani) return Karar.Engel("Şifre alanlarına Nova yazamaz. Şifreyi kendin girmelisin.")
        if (Gizle.hassasMi(metin)) {
            return Karar.Onay("Yazılacak metinde kart/IBAN/kimlik numarası var", sadeceDokunma = true)
        }
        if (paket in AYAR_PAKETLERI) return Karar.Onay("Ayarlara yazı yazılacak: \"${metin.take(40)}\"")
        return Karar.Izin
    }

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
        if (izinVarMi(k)) return "İzin zaten var."
        val evet = Onay.iste(
            "Nova, ${k.aciklama} erişmek istiyor (10 dakika)",
            "Neden: $neden",
            sadeceDokunma = true
        )
        NovaApp.kayit.yaz((if (evet) "İZİN VERİLDİ " else "İZİN REDDİ  ") + "${k.name} — $neden")
        return if (evet) {
            NovaApp.ayarlar.izinVer(k, 10)
            "Kullanıcı 10 dakikalık izin verdi. Para gönderme/satın alma gibi adımlar yine ayrıca onay ister."
        } else "REDDEDİLDİ: Kullanıcı izin vermedi."
    }
}

/** Kişisel bilgileri yapay zekâya gitmeden önce gizler. */
object Gizle {
    private val IBAN = Regex("(?i)\\bTR\\s?\\d{2}(?:\\s?\\d{4}){5}\\s?\\d{2}\\b")
    private val KART_ADAY = Regex("(?<!\\d)(?:\\d[ -]?){12,18}\\d(?!\\d)")
    private val TC_ADAY = Regex("(?<!\\d)[1-9]\\d{10}(?!\\d)")
    private val CVV = Regex("(?i)\\b(cvv2?|cvc2?|güvenlik kodu)\\D{0,6}\\d{3,4}\\b")
    private val KOD_BAGLAMI = Regex(
        "(?iU)(kod|code|şifre|sifre|parola|otp|doğrulama|dogrulama|verification|tek kullanımlık|onay numara|pin)"
    )
    private val KOD = Regex("(?<!\\d)\\d{4,8}(?!\\d)")

    fun temizle(s: String): String {
        if (s.isEmpty()) return s
        var t = IBAN.replace(s, "[IBAN GİZLENDİ]")
        t = CVV.replace(t, "[GÜVENLİK KODU GİZLENDİ]")
        t = KART_ADAY.replace(t) { m ->
            val rakam = m.value.filter { it.isDigit() }
            if (rakam.length in 13..19 && luhn(rakam)) "[KART NO GİZLENDİ]" else m.value
        }
        t = TC_ADAY.replace(t) { m -> if (tcGecerli(m.value)) "[TC NO GİZLENDİ]" else m.value }
        if (KOD_BAGLAMI.containsMatchIn(t)) t = KOD.replace(t, "[KOD GİZLENDİ]")
        return t
    }

    fun hassasMi(s: String): Boolean =
        IBAN.containsMatchIn(s) || CVV.containsMatchIn(s) ||
            KART_ADAY.findAll(s).any { m -> m.value.filter { it.isDigit() }.let { it.length in 13..19 && luhn(it) } } ||
            TC_ADAY.findAll(s).any { tcGecerli(it.value) }

    private fun luhn(d: String): Boolean {
        var toplam = 0
        var ikiKat = false
        for (i in d.length - 1 downTo 0) {
            var r = d[i] - '0'
            if (ikiKat) {
                r *= 2; if (r > 9) r -= 9
            }
            toplam += r
            ikiKat = !ikiKat
        }
        return toplam % 10 == 0
    }

    private fun tcGecerli(t: String): Boolean {
        if (t.length != 11 || t[0] == '0') return false
        val d = t.map { it - '0' }
        val tek = d[0] + d[2] + d[4] + d[6] + d[8]
        val cift = d[1] + d[3] + d[5] + d[7]
        val d10 = ((tek * 7 - cift) % 10 + 10) % 10
        val d11 = (d.take(10).sum()) % 10
        return d[9] == d10 && d[10] == d11
    }
}

/**
 * Kullanıcıdan onay alır. Yapay zekânın iş parçacığını, kullanıcı cevap verene kadar
 * (en fazla 90 sn) bekletir. Cevap gelmezse "hayır" sayılır.
 */
object Onay {
    fun iste(baslik: String, aciklama: String, sadeceDokunma: Boolean): Boolean {
        check(Looper.myLooper() != Looper.getMainLooper()) { "Onay ana iş parçacığında istenemez" }
        val latch = CountDownLatch(1)
        val sonuc = AtomicBoolean(false)
        val bitti = AtomicBoolean(false)
        val cevap: (Boolean) -> Unit = { v ->
            if (bitti.compareAndSet(false, true)) {
                sonuc.set(v); latch.countDown()
            }
        }
        NovaApp.ana.post {
            val gosterildi = KontrolServisi.ornek?.onayGoster(baslik, aciklama, sadeceDokunma, cevap)
                ?: MainActivity.gorunur?.onayGoster(baslik, aciklama, sadeceDokunma, cevap)
                ?: false
            if (!gosterildi) cevap(false) else AsistanServisi.ornek?.sesliOnay(baslik, sadeceDokunma, cevap)
        }
        latch.await(90, TimeUnit.SECONDS)
        bitti.set(true)
        NovaApp.ana.post {
            KontrolServisi.ornek?.onayKapat()
            MainActivity.gorunur?.onayKapat()
            AsistanServisi.ornek?.onayBitti()
        }
        return sonuc.get()
    }
}
