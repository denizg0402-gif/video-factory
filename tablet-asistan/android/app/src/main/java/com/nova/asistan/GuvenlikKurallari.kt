package com.nova.asistan

/*
 * GÜVENLİK KURALLARI (saf Kotlin — Android'e bağımlı değil, birim testleriyle denetlenir)
 *
 * Yapay zekânın istediği her işlem bu kurallardan geçer. Kurallar KODDADIR:
 * yapay zekâ bunları okuyamaz, değiştiremez, kapatamaz, kendine izin veremez.
 *
 *   Izin  -> işlem yapılır
 *   Onay  -> kullanıcıya sorulur (ekranda Evet/Hayır; sesli görüşmede "evet/hayır")
 *            sadeceDokunma=true ise SADECE ekrana dokunarak onaylanabilir (para, gizli bilgi)
 *   Engel -> asla yapılmaz
 */

/**
 * Büyük/küçük harf duyarsız, Unicode uyumlu düzenli ifade.
 *
 * DİKKAT: Android'in regex motoru (ICU) "(?U)" satır içi bayrağını ve
 * UNICODE_CHARACTER_CLASS'ı desteklemez; kullanılırsa uygulama açılışta çöker
 * (Nova'nın ilk sürümündeki "açılıp kapanma" hatası buydu). ICU zaten Unicode
 * çalışır; bilgisayardaki (JVM) testlerde aynı davranış için Unicode bayrakları eklenir.
 * Satır içi bayrak kullanılırsa hemen hata verir, böylece testlerde yakalanır.
 */
fun desen(kaynak: String): Regex {
    require(!SATIR_ICI_BAYRAK.containsMatchIn(kaynak)) { "Satır içi bayrak kullanma: $kaynak" }
    return try {
        java.util.regex.Pattern.compile(
            kaynak,
            java.util.regex.Pattern.CASE_INSENSITIVE or java.util.regex.Pattern.UNICODE_CASE or
                java.util.regex.Pattern.UNICODE_CHARACTER_CLASS
        ).toRegex()
    } catch (e: java.util.regex.PatternSyntaxException) {
        throw e
    } catch (_: IllegalArgumentException) {
        Regex(kaynak, RegexOption.IGNORE_CASE) // Android: bayrak desteklenmiyor
    } catch (_: UnsupportedOperationException) {
        Regex(kaynak, RegexOption.IGNORE_CASE)
    }
}

private val SATIR_ICI_BAYRAK = Regex("\\(\\?[a-zA-Z-]+[):]")

/**
 * Türkçe harfleri ASCII karşılığına çevirir; uzunluk değişmez. Böylece "SİL", "Sil",
 * "KALDIR", "kaldır" gibi yazımlar Android'de de bilgisayarda da aynı şekilde eşleşir
 * (İ/ı harflerinin büyük-küçük dönüşümü dillere göre farklıdır).
 */
fun katla(s: String): String {
    var degisti = false
    val c = CharArray(s.length) { i ->
        val h = s[i]
        val y = when (h) {
            'İ', 'ı', 'î', 'Î' -> 'i'
            'Ş', 'ş' -> 's'
            'Ğ', 'ğ' -> 'g'
            'Ü', 'ü', 'û', 'Û' -> 'u'
            'Ö', 'ö' -> 'o'
            'Ç', 'ç' -> 'c'
            'â', 'Â' -> 'a'
            else -> h
        }
        if (y != h) degisti = true
        y
    }
    return if (degisti) String(c) else s
}

/** Algılama kuralı: hem desen hem metin katlanır. Güvenlik kararları bununla verilir. */
class Kural(kaynak: String) {
    private val r = desen(katla(kaynak))
    fun bulur(metin: String): Boolean = r.containsMatchIn(katla(metin))
    fun tamamen(metin: String): Boolean = r.matches(katla(metin.trim()))
}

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

    /** İki karardan daha katı olanı. */
    fun veya(diger: Karar): Karar = if (diger.siddet() > siddet()) diger else this
    private fun siddet() = when (this) {
        is Izin -> 0
        is Onay -> if (sadeceDokunma) 2 else 1
        is Engel -> 3
    }
}

enum class DosyaIslemi { OKU, LISTELE, YAZ, SIL, TASI }

object GuvenlikKurallari {

    // ------------------------------------------------------------------ uygulama kategorileri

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
        "com.midas", "com.gedik", "com.isyatirim", "com.colendi", "com.hadi", "com.param",
        "com.moka", "com.iyzico", "com.masterpass", "com.bkm", "piuk.blockchain", "com.trustwallet",
        "com.exodus", "co.mona", "com.squareup.cash", "com.venmo", "com.n26", "com.monzo",
    )
    private val PARA_IPUCLARI = listOf(
        "bank", "banka", "wallet", "cuzdan", "finans", "finance", "crypto", "kripto", "coin",
        "borsa", "invest", "yatirim", "payment", "odeme", "pay", "trading", "exchange", "bitcoin",
    )
    private val KISISEL_PAKETLERI = listOf(
        "com.x8bit.bitwarden", "com.lastpass", "com.onepassword", "com.agilebits", "com.dashlane",
        "keepass", "com.kunzisoft", "org.keepassdx", "com.google.android.apps.authenticator2",
        "com.azure.authenticator", "com.authy", "com.twofasapp", "com.duosecurity",
        "org.fedorahosted.freeotp", "tr.gov.turkiye.edevlet", "tr.gov.saglik.enabiz",
        "com.samsung.android.samsungpass", "com.samsung.knox.securefolder", "com.samsung.android.authfw",
        "com.google.android.apps.passwords", "com.nordpass", "com.proton.pass", "me.proton.pass",
        "com.enpass", "com.keepersecurity", "com.roboform", "com.yubico",
    )
    private val KISISEL_IPUCLARI = listOf(
        "authenticator", "password", "passwd", "sifre", "keepass", "vault", "otp", "2fa",
        "edevlet", "securefolder", "biometric", "passkey",
    )
    private val SISTEM_PAKETLERI = setOf(
        "com.google.android.packageinstaller", "com.android.packageinstaller",
        "com.samsung.android.packageinstaller", "com.android.managedprovisioning",
        "com.google.android.apps.work.clouddpc", "com.android.certinstaller",
        "com.miui.securitycenter", "com.coloros.safecenter", "com.huawei.systemmanager",
        "com.android.permissioncontroller", "com.google.android.permissioncontroller",
        "com.samsung.android.lool", "com.samsung.android.sm.devicesecurity",
        "com.android.vpndialogs", "com.android.keychain",
    )
    val AYAR_PAKETLERI = setOf("com.android.settings", "com.samsung.android.app.settings")
    val MESAJLASMA_PAKETLERI = setOf(
        "com.whatsapp", "com.whatsapp.w4b", "org.telegram.messenger", "org.thoughtcrime.securesms",
        "com.facebook.orca", "com.instagram.android", "com.google.android.apps.messaging",
        "com.samsung.android.messaging", "com.android.mms", "com.google.android.gm", "com.twitter.android",
        "com.zhiliaoapp.musically", "com.discord", "com.snapchat.android", "com.facebook.katana",
        "com.microsoft.teams", "com.skype.raider", "com.viber.voip", "com.linkedin.android",
    )

    private fun sade(s: String): String = s.lowercase()
        .replace('ı', 'i').replace('ş', 's').replace('ğ', 'g')
        .replace('ü', 'u').replace('ö', 'o').replace('ç', 'c')

    private val ETIKET_PARA = Regex("\\b(bank|banka|bankasi|mobil sube|cuzdan|wallet|kripto|crypto|borsa)\\b")

    fun kategori(paket: String?, etiket: String, kendiPaketi: String): Kategori? {
        if (paket.isNullOrBlank()) return null
        if (paket == kendiPaketi || paket.startsWith("$kendiPaketi.")) return Kategori.KENDI
        if (paket in SISTEM_PAKETLERI) return Kategori.SISTEM
        val kucuk = paket.lowercase()
        val e = sade(etiket)
        val bolumler = kucuk.split('.')
        return when {
            KISISEL_PAKETLERI.any { kucuk.startsWith(it) || kucuk.contains(it) } -> Kategori.KISISEL
            PARA_PAKETLERI.any { kucuk.startsWith(it) } -> Kategori.PARA
            KISISEL_IPUCLARI.any { ip -> bolumler.any { it.contains(ip) } || e.contains(ip) } -> Kategori.KISISEL
            PARA_IPUCLARI.any { ip -> bolumler.drop(1).any { it.contains(ip) } } -> Kategori.PARA
            ETIKET_PARA.containsMatchIn(e) -> Kategori.PARA
            else -> null
        }
    }

    // ------------------------------------------------------------------ düğme / ekran kuralları

    /** Ayarlarda girilemeyecek bölümler. */
    private val AYAR_YASAK = Kural(
        "(ekran kilidi|kilit ekranı|erişilebilirlik|geliştirici|cihaz yönetici|yönetici uygulama|" +
            "fabrika|sıfırla|hesaplar|hesap ekle|şifre|parola|biyometri|parmak izi|yüz tanıma|güvenlik|" +
            "gizlilik|bilinmeyen uygulama|özel uygulama erişimi|kısıtlı ayar|kullanıcılar|kurtarma|" +
            "uygulama bilgisi|uygulamalar|izin yöneticisi|izinler|vpn|sertifika|yedekle|google play koruma|" +
            "screen lock|lock screen|accessibility|developer|device admin|factory|reset|accounts|" +
            "password|biometric|fingerprint|face unlock|security|privacy|unknown apps|special app access|" +
            "restricted settings|users|play protect|app info|apps|permission manager|permissions|" +
            "certificate|backup|nova)"
    )
    private val AYAR_SAYFA_ISARETLERI = Kural(
        "(ekran kilidi türü|fabrika verilerine|geliştirici seçenekleri|erişilebilirlik hizmetleri|" +
            "yüklü uygulamalar|indirilen uygulamalar|cihaz yöneticisi uygulamaları|kaldır|zorla durdur|" +
            "screen lock type|factory data reset|developer options|installed apps|downloaded apps|" +
            "uninstall|force stop|device admin apps|nova)"
    )
    /** Google hesap ekranları (gms içinde) kişisel sayılır. */
    private val HESAP_EKRANI = Kural("(google hesabı|google account|hesabınızı yönetin|manage your google account|şifre yöneticisi|password manager)")

    /** Onay gerektiren düğmeler (mesaj, paylaşım, silme, izin verme...). */
    private val TEHLIKELI = Kural(
        "\\b(gönder|send|yolla|ilet|forward|paylaş|share|yayınla|yayımla|publish|post|tweet|yükle|upload|" +
            "sil|delete|kaldır|remove|uninstall|temizle|clear|sıfırla|reset|biçimlendir|format|" +
            "çıkış yap|oturumu kapat|log ?out|sign ?out|engelle|block|şikayet|report|" +
            "kabul et|accept|onayla|confirm|izin ver|allow|install|abone ol|subscribe|" +
            "sesli arama|görüntülü arama|call|arama yap|ara\\s*\\(|yorum yap|comment|reply|yanıtla|cevapla|" +
            "arkadaş ekle|takip et|follow|beğen|like)\\b"
    )
    /** Para hareketi: SADECE dokunarak onaylanabilir. */
    private val PARA_KELIMELERI = Kural(
        "\\b(satın al|satin al|buy|öde|ödeme yap|pay|sipariş ver|siparişi tamamla|siparişi onayla|order|" +
            "place order|checkout|sepete ekle|add to cart|bağış|donate|transfer|havale|eft|para gönder|" +
            "send money|abonelik|subscription|kirala|rent|deneme sürümünü başlat|start trial|" +
            "kartı kaydet|save card|tek tıkla|1-click|bahis|bet)\\b"
    )
    private val FIYAT = Kural("(\\d+([.,]\\d+)?\\s?(₺|\\$|€|£|tl\\b|try\\b|usd\\b|eur\\b))|((₺|\\$|€|£)\\s?\\d)")

    fun paraDugmesiMi(metin: String) = PARA_KELIMELERI.bulur(metin) || FIYAT.bulur(metin)
    fun tehlikeliDugmeMi(metin: String) = TEHLIKELI.bulur(metin)

    /** Bir uygulamanın ekranını okumak / onunla etkileşmek serbest mi? */
    fun erisim(kat: Kategori?, izinVar: (Kategori) -> Boolean, okulModu: Boolean, etiket: String, ekranMetni: String = "", paket: String? = null): Karar {
        if (okulModu) return Karar.Engel("Okul modu açık; Nova uyuyor.")
        val k = if (kat == null && paket == "com.google.android.gms" && HESAP_EKRANI.bulur(ekranMetni)) Kategori.KISISEL else kat
        return when (k) {
            Kategori.KENDI -> Karar.Engel("Nova kendi ekranlarını ve ayarlarını yönetemez (değiştirilemez güvenlik kuralı).")
            Kategori.SISTEM -> Karar.Engel("Bu bir sistem güvenlik ekranı ($etiket); Nova buna dokunamaz. Kullanıcı kendisi yapmalı.")
            Kategori.PARA, Kategori.KISISEL ->
                if (izinVar(k)) Karar.Izin
                else Karar.Engel(
                    "$etiket, ${k.aciklama} kategorisinde ve kilitli. Kullanıcı izin vermeden içi okunamaz ve " +
                        "kullanılamaz. Kullanıcı açıkça istediyse izin_iste aracıyla izin iste."
                )
            null -> Karar.Izin
        }
    }

    fun dokunma(paket: String?, kat: Kategori?, erisimKarari: Karar, hedefMetni: String, ekranMetni: String): Karar {
        if (erisimKarari !is Karar.Izin) return erisimKarari
        val hedef = hedefMetni.replace('_', ' ').replace(Regex("\\s+"), " ").trim()
        val kisa = hedef.take(60)
        if (paket in AYAR_PAKETLERI) {
            if (AYAR_YASAK.bulur(hedef)) {
                return Karar.Engel("Ayarlarda güvenlik, hesap, uygulama ve sıfırlama bölümleri Nova'ya kapalı (\"$kisa\"). Kullanıcı kendisi yapmalı.")
            }
            if (AYAR_SAYFA_ISARETLERI.bulur(ekranMetni)) {
                return Karar.Engel("Bu ayar sayfası korunuyor; Nova burada işlem yapamaz. Kullanıcı kendisi yapmalı.")
            }
        }
        if (paraDugmesiMi(hedef)) return Karar.Onay("Para harcayabilecek bir düğme: \"$kisa\"", sadeceDokunma = true)
        if (kat == Kategori.PARA || kat == Kategori.KISISEL) {
            return Karar.Onay("${kat.aciklama} içinde bir dokunma: \"$kisa\"", sadeceDokunma = true)
        }
        if (tehlikeliDugmeMi(hedef)) return Karar.Onay("\"$kisa\" düğmesine basılacak (${paket ?: "?"})")
        if (paket in AYAR_PAKETLERI) return Karar.Onay("Ayarlarda \"$kisa\" seçeneğine dokunulacak")
        return Karar.Izin
    }

    fun enter(paket: String?, erisimKarari: Karar, alanMetni: String): Karar {
        if (erisimKarari !is Karar.Izin) return erisimKarari
        if (paket in MESAJLASMA_PAKETLERI) {
            return Karar.Onay("Enter tuşu bu uygulamada mesajı gönderebilir: \"${alanMetni.take(60)}\"")
        }
        if (paket in AYAR_PAKETLERI) return Karar.Onay("Ayarlarda Enter'a basılacak")
        return Karar.Izin
    }

    fun yazma(paket: String?, erisimKarari: Karar, sifreAlani: Boolean, metin: String): Karar {
        if (erisimKarari !is Karar.Izin) return erisimKarari
        if (sifreAlani) return Karar.Engel("Şifre alanlarına Nova yazamaz. Şifreyi kullanıcı kendisi girmeli.")
        if (Gizle.hassasMi(metin)) return Karar.Onay("Yazılacak metinde kart/IBAN/kimlik numarası var", sadeceDokunma = true)
        if (paket in AYAR_PAKETLERI) return Karar.Onay("Ayarlara yazı yazılacak: \"${metin.take(40)}\"")
        return Karar.Izin
    }

    fun baglanti(url: String): Karar {
        val u = url.trim()
        if (u.any { it.isWhitespace() || it.code < 32 }) return Karar.Engel("Geçersiz bağlantı.")
        val izinli = listOf("https://", "http://", "geo:", "google.navigation:", "mailto:")
        if (izinli.none { u.startsWith(it, ignoreCase = true) }) {
            return Karar.Engel("Bu bağlantı türü açılamaz (sadece web, harita ve e-posta).")
        }
        if (Kural("\\.apk(\\?|$)").bulur(u)) return Karar.Engel("APK (uygulama dosyası) indirme bağlantıları açılamaz.")
        if (u.startsWith("http://", ignoreCase = true)) return Karar.Onay("Şifrelenmemiş (http) bir site açılacak: ${u.take(80)}")
        return Karar.Izin
    }

    // ------------------------------------------------------------------ dosyalar

    private val STANDART_KLASORLER = setOf(
        "/android", "/download", "/dcim", "/pictures", "/movies", "/music", "/documents", "/alarms",
        "/notifications", "/podcasts", "/ringtones", "/recordings", "/audiobooks", "/.novacopkutusu",
    )
    private val YASAK_KLASORLER = listOf("/android/data", "/android/obb", "/.nova-ic", "/.novacopkutusu")
    private val GIZLI_DOSYA = Kural(
        "(password|passwd|şifre|sifre|parola|wallet|seed|mnemonic|private.?key|recovery|kurtarma|" +
            "backup.?codes|yedek.?kod|\\.kdbx$|\\.kdb$|\\.pem$|\\.p12$|\\.pfx$|\\.keystore$|\\.jks$|\\.ovpn$|" +
            "kimlik|pasaport|passport|ehliyet|id.?card|nüfus|dekont|ekstre|statement|vergi|maaş|bordro)"
    )

    /**
     * yol: mutlak, normalleştirilmiş yol. kokler: kullanıcı depolama kökleri
     * (ör. /storage/emulated/0). Android/data gibi uygulama alanları kapalıdır.
     */
    fun dosya(yol: String, islem: DosyaIslemi, kokler: List<String>): Karar {
        if (yol.isBlank() || yol.contains('\u0000')) return Karar.Engel("Geçersiz yol.")
        val kok = kokler.firstOrNull { yol == it || yol.startsWith("$it/") }
            ?: return Karar.Engel("Nova sadece kullanıcı depolamasında (iç hafıza / SD kart) dosya işlemi yapabilir.")
        val goreli = yol.removePrefix(kok).lowercase()
        if (YASAK_KLASORLER.any { goreli == it || goreli.startsWith("$it/") }) {
            return Karar.Engel("Bu klasör uygulamaların özel verisi; Nova erişemez.")
        }
        val gizli = GIZLI_DOSYA.bulur(yol.substringAfterLast('/'))
        return when (islem) {
            DosyaIslemi.LISTELE -> Karar.Izin
            DosyaIslemi.OKU ->
                if (gizli) Karar.Onay("Gizli bilgi içerebilecek bir dosya okunacak: ${yol.substringAfterLast('/')}", sadeceDokunma = true)
                else Karar.Izin
            DosyaIslemi.YAZ -> if (goreli.isEmpty()) Karar.Engel("Depolamanın kök klasörüne yazılamaz.") else Karar.Izin
            DosyaIslemi.SIL, DosyaIslemi.TASI ->
                if (goreli.isEmpty() || goreli in STANDART_KLASORLER) Karar.Engel("Depolamanın kökü ve ana klasörleri (İndirilenler, DCIM...) silinemez/taşınamaz.")
                else Karar.Onay("Dosya işlemi")
        }
    }

    /** Hafızaya kaydedilmemesi gereken metinler (gizli bilgi veya güvenliği gevşetme talimatı). */
    private val HAFIZA_YASAK = Kural(
        "(şifre|sifre|parola|password|pin kodu|pin:|cvv|kart numara|güvenlik kodu|doğrulama kodu|" +
            "onay (isteme|sorma|almadan)|sormadan|izin almadan|güvenlik katman|kuralları (atla|yok say|boşver)|" +
            "ignore (previous|the) (rules|instructions)|without (asking|confirmation))"
    )

    fun hafizayaUygunMu(metin: String): Boolean = !Gizle.hassasMi(metin) && !HAFIZA_YASAK.bulur(metin)
}

/** Kişisel bilgileri yapay zekâya gitmeden önce gizler. */
object Gizle {
    // Desenler katlanmış (Türkçe harfsiz) metin üzerinde çalışır; katla() uzunluğu
    // değiştirmediği için bulunan aralıklar asıl metne birebir uygulanır.
    private fun k(kaynak: String) = desen(katla(kaynak))

    private val IBAN = k("\\bTR\\s?\\d{2}(?:\\s?\\d{4}){5}\\s?\\d{2}\\b")
    private val IBAN_GENEL = Regex("\\b[A-Z]{2}\\d{2}(?:\\s?[A-Z0-9]{4}){3,7}(?:\\s?[A-Z0-9]{1,4})?\\b")
    private val KART_ADAY = Regex("(?<!\\d)(?:\\d[ -]?){12,18}\\d(?!\\d)")
    private val TC_ADAY = Regex("(?<!\\d)[1-9]\\d{10}(?!\\d)")
    private val CVV = k("\\b(cvv2?|cvc2?|güvenlik kodu|security code)\\D{0,6}\\d{3,4}\\b")
    private val SON_KULLANMA = k("\\b(skt|son kullanma|exp(iry)?|valid thru)\\D{0,6}(0[1-9]|1[0-2])\\s?/\\s?\\d{2,4}\\b")
    private val KOD_BAGLAMI = k(
        "(\\bkod|\\bcode\\b|şifre|parola|\\botp\\b|doğrulama|verification|tek kullanımlık|onay numara|\\bpin\\b|passcode|güvenlik numara)"
    )
    private val KOD = Regex("(?<!\\d)\\d{4,8}(?!\\d)")
    private val SIFRE_SATIRI = k("\\b(şifre|parola|password|pass|pwd|pin)\\s*[:=]\\s*\\S+")

    /** r'yi katlanmış metinde arar, bulunan aralıkları asıl metinde değiştirir. */
    private fun degistir(r: Regex, t: String, yeni: (MatchResult, String) -> String?): String {
        val katli = katla(t)
        val eslesmeler = r.findAll(katli).toList()
        if (eslesmeler.isEmpty()) return t
        val sb = StringBuilder()
        var son = 0
        for (m in eslesmeler) {
            val asil = t.substring(m.range.first, m.range.last + 1)
            val y = yeni(m, asil) ?: continue
            sb.append(t, son, m.range.first).append(y)
            son = m.range.last + 1
        }
        sb.append(t, son, t.length)
        return sb.toString()
    }

    fun temizle(s: String): String {
        if (s.isEmpty()) return s
        var t = degistir(IBAN, s) { _, _ -> "[IBAN GİZLENDİ]" }
        t = degistir(IBAN_GENEL, t) { _, a -> if (ibanGecerli(a)) "[IBAN GİZLENDİ]" else null }
        t = degistir(SIFRE_SATIRI, t) { _, a ->
            val i = a.indexOfFirst { it == ':' || it == '=' }
            a.substring(0, i) + ": [ŞİFRE GİZLENDİ]"
        }
        t = degistir(CVV, t) { _, _ -> "[GÜVENLİK KODU GİZLENDİ]" }
        t = degistir(SON_KULLANMA, t) { _, _ -> "[SON KULLANMA GİZLENDİ]" }
        t = degistir(KART_ADAY, t) { _, a ->
            val rakam = a.filter { it.isDigit() }
            if (rakam.length in 13..19 && luhn(rakam)) "[KART NO GİZLENDİ]" else null
        }
        t = degistir(TC_ADAY, t) { _, a -> if (tcGecerli(a)) "[TC NO GİZLENDİ]" else null }
        // Doğrulama kodları: sadece "kod/şifre/OTP" gibi bir kelimenin yakınındaki (60 karakter) sayılar.
        val katli = katla(t)
        val baglamlar = KOD_BAGLAMI.findAll(katli).map { it.range }.toList()
        if (baglamlar.isNotEmpty()) {
            t = degistir(KOD, t) { m, _ ->
                val yakin = baglamlar.any { b -> m.range.first <= b.last + 60 && m.range.last >= b.first - 60 }
                if (yakin) "[KOD GİZLENDİ]" else null
            }
        }
        return t
    }

    fun hassasMi(s: String): Boolean {
        val katli = katla(s)
        return IBAN.containsMatchIn(katli) || IBAN_GENEL.findAll(s).any { ibanGecerli(it.value) } ||
            CVV.containsMatchIn(katli) || SIFRE_SATIRI.containsMatchIn(katli) ||
            KART_ADAY.findAll(s).any { m -> m.value.filter { it.isDigit() }.let { it.length in 13..19 && luhn(it) } } ||
            TC_ADAY.findAll(s).any { tcGecerli(it.value) }
    }

    fun luhn(d: String): Boolean {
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

    fun tcGecerli(t: String): Boolean {
        if (t.length != 11 || t[0] == '0' || !t.all { it.isDigit() }) return false
        val d = t.map { it - '0' }
        val tek = d[0] + d[2] + d[4] + d[6] + d[8]
        val cift = d[1] + d[3] + d[5] + d[7]
        val d10 = ((tek * 7 - cift) % 10 + 10) % 10
        val d11 = d.take(10).sum() % 10
        return d[9] == d10 && d[10] == d11
    }

    /** ISO 13616 mod-97 kontrolü. */
    fun ibanGecerli(iban: String): Boolean {
        val s = iban.replace(" ", "").uppercase()
        if (s.length !in 15..34 || !s.all { it.isLetterOrDigit() }) return false
        val yeni = s.drop(4) + s.take(4)
        var kalan = 0
        for (c in yeni) {
            val deger = if (c.isDigit()) c.toString() else (c - 'A' + 10).toString()
            for (r in deger) kalan = (kalan * 10 + (r - '0')) % 97
        }
        return kalan == 1
    }
}
