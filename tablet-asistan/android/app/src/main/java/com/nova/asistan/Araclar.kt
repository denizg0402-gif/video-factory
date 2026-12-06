package com.nova.asistan

import android.Manifest
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.BatteryManager
import android.os.Environment
import android.os.StatFs
import android.os.SystemClock
import android.provider.AlarmClock
import android.provider.CalendarContract
import android.provider.ContactsContract
import android.provider.MediaStore
import android.provider.Settings
import android.view.KeyEvent
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date

/** Yapay zekânın kullanabildiği araçların tanımları ve çalıştırıcısı. */
class AracYurutucu(private val ctx: Context) {

    private val videolar = mutableListOf<Pair<Uri, String>>()

    // ------------------------------------------------------------------ tanımlar

    private fun p(tip: String, aciklama: String, secenekler: List<String>? = null): JSONObject =
        JSONObject().put("type", tip).put("description", aciklama).also {
            if (secenekler != null) it.put("enum", JSONArray(secenekler))
        }

    private fun arac(ad: String, aciklama: String, vararg ozellikler: Pair<String, JSONObject>, zorunlu: List<String>? = null): JSONObject {
        val props = JSONObject()
        ozellikler.forEach { props.put(it.first, it.second) }
        return JSONObject().put("name", ad).put("description", aciklama).put(
            "input_schema", JSONObject().put("type", "object").put("properties", props)
                .put("required", JSONArray(zorunlu ?: ozellikler.map { it.first }))
        )
    }

    fun tanimlar(): JSONArray {
        val dizi = JSONArray()
        listOf(
            arac("ekrani_oku", "Ekrandaki tüm yazıları ve öğeleri numaralı liste olarak okur. Ekranla ilgili her işten önce ve her dokunuştan sonra bunu kullan; ucuz ve hızlıdır."),
            arac("ekran_goruntusu", "Ekranın fotoğrafını çeker. Sadece görsel bir şeyi (resim, video karesi, düzen) görmen gerekiyorsa veya ekrani_oku yetersizse kullan."),
            arac("ogeye_dokun", "ekrani_oku listesindeki numaralı öğeye dokunur.",
                "no" to p("integer", "Öğe numarası"), "uzun_bas" to p("boolean", "Uzun basmak için true"),
                zorunlu = listOf("no")),
            arac("koordinata_dokun", "Ekran görüntüsündeki x,y noktasına dokunur (sadece ekran_goruntusu sonrası).",
                "x" to p("number", "x"), "y" to p("number", "y"), "uzun_bas" to p("boolean", "Uzun bas"),
                zorunlu = listOf("x", "y")),
            arac("yazi_yaz", "Bir yazı alanına metin yazar (Türkçe karakter destekler).",
                "no" to p("integer", "Yazı alanının öğe numarası; odaktaki alan için -1"),
                "metin" to p("string", "Yazılacak metin"),
                "sonuna_ekle" to p("boolean", "true: mevcut yazının sonuna ekler, false: yerine yazar"),
                zorunlu = listOf("no", "metin")),
            arac("klavye_enter", "Odaktaki yazı alanında klavyenin Enter/Ara/Git tuşuna basar."),
            arac("kaydir", "Sayfayı kaydırır. asagi = sayfanın daha aşağısını göster.",
                "yon" to p("string", "Yön", listOf("asagi", "yukari", "sola", "saga"))),
            arac("tus", "Sistem tuşu.", "ad" to p("string", "Tuş", listOf("geri", "ana_ekran", "son_uygulamalar", "bildirim_paneli", "hizli_ayarlar"))),
            arac("bekle", "Bir şeyin yüklenmesi için bekler (en fazla 10 sn).", "saniye" to p("number", "Saniye")),
            arac("uygulama_ac", "Adıyla bir uygulamayı açar (ör. 'YouTube', 'WhatsApp', 'Claude', 'Ayarlar').",
                "ad" to p("string", "Uygulama adı veya paket adı")),
            arac("uygulamalari_listele", "Yüklü uygulamaların adlarını listeler."),
            arac("baglanti_ac", "Bir web adresini, harita konumunu veya yol tarifini açar. https://, geo:, google.navigation:q=..., mailto: desteklenir.",
                "url" to p("string", "Adres")),
            arac("ayarlari_ac", "Tabletin ayarlar sayfalarından birini açar.",
                "bolum" to p("string", "Bölüm", listOf("wifi", "bluetooth", "ekran", "ses", "pil", "depolama", "konum", "genel"))),
            arac("bildirimleri_oku", "Tabletteki bildirimleri okur (ör. WhatsApp'a kim yazmış).",
                "uygulama" to p("string", "Sadece bu uygulamanın bildirimleri (ör. 'WhatsApp'); hepsi için boş bırak"),
                zorunlu = listOf()),
            arac("bildirime_cevap_ver", "Cevaplanabilir bir bildirime (ör. WhatsApp mesajı) doğrudan cevap yazar. Kullanıcı onayı istenir.",
                "no" to p("integer", "bildirimleri_oku listesindeki numara"), "metin" to p("string", "Cevap")),
            arac("whatsapp_mesaj_gonder", "Rehberdeki bir kişiye WhatsApp mesajı gönderir. Kullanıcı onayı istenir. Kişi bulunamazsa veya birden çok eşleşme varsa sana söyler.",
                "kisi" to p("string", "Rehberdeki adı"), "mesaj" to p("string", "Gönderilecek mesaj")),
            arac("alarm_kur", "Alarm kurar.", "saat" to p("integer", "0-23"), "dakika" to p("integer", "0-59"),
                "etiket" to p("string", "Alarm adı"), zorunlu = listOf("saat", "dakika")),
            arac("zamanlayici_kur", "Geri sayım zamanlayıcısı kurar.", "saniye" to p("integer", "Süre (saniye)"),
                "etiket" to p("string", "Ad"), zorunlu = listOf("saniye")),
            arac("takvime_ekle", "Takvime etkinlik/hatırlatma ekleme ekranını doldurup açar; sonra 'Kaydet'e dokunman gerekir.",
                "baslik" to p("string", "Başlık"), "baslangic" to p("string", "YYYY-AA-GG SS:DD"),
                "sure_dakika" to p("integer", "Süre"), zorunlu = listOf("baslik", "baslangic")),
            arac("ses_seviyesi", "Medya ses seviyesini ayarlar.", "yuzde" to p("integer", "0-100")),
            arac("medya", "Çalan müzik/videoyu kontrol eder.", "komut" to p("string", "Komut", listOf("oynat_duraklat", "sonraki", "onceki", "durdur"))),
            arac("cihaz_durumu", "Saat, tarih, pil, şarj, depolama ve internet durumunu verir."),
            arac("videolari_listele", "Tabletteki son videoları listeler (YouTube'a yüklemek için)."),
            arac("video_fabrikasi_indir", "Kullanıcının GitHub'daki video fabrikasının ürettiği son videoyu (ve başlık/açıklama/etiket bilgisini) tablete indirir.",
                "tur" to p("string", "short = kısa dikey video, long = uzun video", listOf("short", "long"))),
            arac("youtube_yukleme_ac", "Bir videoyu YouTube uygulamasının yükleme ekranında açar. Ardından ekrani_oku ile başlık/açıklama alanlarını doldur; 'Yükle' adımında kullanıcı onayı istenir.",
                "video_no" to p("integer", "videolari_listele veya video_fabrikasi_indir'in verdiği numara")),
            arac("not_kaydet", "Kullanıcı hakkında kalıcı bir not saklar (tercihler, hatırlanacak şeyler). Şifre, kart, kimlik gibi gizli bilgileri ASLA kaydetme.",
                "not" to p("string", "Not")),
            arac("notu_sil", "Kayıtlı bir notu siler.", "no" to p("integer", "Notun sırası (0'dan başlar)")),
            arac("izin_iste", "Kullanıcı AÇIKÇA istediğinde, kilitli bir kategoriye (banka/ödeme veya şifre/kimlik uygulamaları) 10 dakikalık erişim izni ister. İzni sadece kullanıcı ekrana dokunarak verebilir.",
                "kategori" to p("string", "Kategori", listOf("para", "kisisel")), "neden" to p("string", "Kullanıcıya gösterilecek neden")),
            arac("okul_modu", "Kullanıcı okul moduna geçmek istediğinde (derse girdiğinde, 'okul modu', 'sus artık okuldayım' gibi) çağır. Nova tamamen uykuya geçer; kullanıcı uygulama simgesine dokunana kadar uyanmaz."),
        ).forEach { dizi.put(it) }
        // Anthropic sunucusunda çalışan web araması: hava durumu, haberler, güncel bilgiler.
        val arama = JSONObject().put("type", "web_search_20260318").put("name", "web_search").put("max_uses", 5)
        val konum = JSONObject().put("type", "approximate").put("country", "TR").put("timezone", "Europe/Istanbul")
        if (NovaApp.ayarlar.sehir.isNotBlank()) konum.put("city", NovaApp.ayarlar.sehir)
        arama.put("user_location", konum)
        dizi.put(arama)
        return dizi
    }

    companion object {
        fun aciklama(ad: String, g: JSONObject): String = when (ad) {
            "ekrani_oku" -> "👀 Ekranı okuyorum"
            "ekran_goruntusu" -> "📸 Ekrana bakıyorum"
            "ogeye_dokun", "koordinata_dokun" -> "👆 Dokunuyorum"
            "yazi_yaz" -> "⌨️ Yazıyorum"
            "kaydir" -> "↕️ Kaydırıyorum"
            "uygulama_ac" -> "📱 ${g.optString("ad")} açılıyor"
            "bildirimleri_oku" -> "🔔 Bildirimlere bakıyorum"
            "whatsapp_mesaj_gonder", "bildirime_cevap_ver" -> "💬 Mesaj hazırlıyorum"
            "video_fabrikasi_indir" -> "⬇️ Video indiriliyor"
            "youtube_yukleme_ac" -> "▶️ YouTube açılıyor"
            "bekle" -> "⏳ Bekliyorum"
            else -> "⚙️ $ad"
        }
    }

    // ------------------------------------------------------------------ çalıştırma

    private val kontrol: KontrolServisi?
        get() = KontrolServisi.ornek

    private fun kontrolGerekli(): String =
        "HATA: Ekran kontrolü kapalı. Kullanıcı Nova'da 'Ekran kontrolü' iznini (Erişilebilirlik) açmalı."

    fun calistir(ad: String, g: JSONObject): Any {
        if (NovaApp.ayarlar.okulModu && ad != "okul_modu") return "HATA: Okul modu açık."
        return try {
            when (ad) {
                "ekrani_oku" -> kontrol?.ekraniOku() ?: kontrolGerekli()
                "ekran_goruntusu" -> kontrol?.ekranGoruntusu() ?: kontrolGerekli()
                "ogeye_dokun" -> kontrol?.ogeyeDokun(g.optInt("no", -1), g.optBoolean("uzun_bas")) ?: kontrolGerekli()
                "koordinata_dokun" -> kontrol?.koordinataDokun(g.optDouble("x"), g.optDouble("y"), g.optBoolean("uzun_bas")) ?: kontrolGerekli()
                "yazi_yaz" -> kontrol?.yaz(g.optInt("no", -1), g.optString("metin"), g.optBoolean("sonuna_ekle")) ?: kontrolGerekli()
                "klavye_enter" -> kontrol?.klavyeEnter() ?: kontrolGerekli()
                "kaydir" -> kontrol?.kaydir(g.optString("yon", "asagi")) ?: kontrolGerekli()
                "tus" -> kontrol?.tus(g.optString("ad")) ?: kontrolGerekli()
                "bekle" -> {
                    SystemClock.sleep((g.optDouble("saniye", 2.0).coerceIn(0.2, 10.0) * 1000).toLong()); "Beklendi."
                }
                "uygulama_ac" -> uygulamaAc(g.optString("ad"))
                "uygulamalari_listele" -> Uygulamalar.baslatilabilirler(ctx).joinToString("\n") { "${it.first} (${it.second})" }
                "baglanti_ac" -> baglantiAc(g.optString("url"))
                "ayarlari_ac" -> ayarlariAc(g.optString("bolum"))
                "bildirimleri_oku" -> BildirimServisi.ornek?.listele(g.optString("uygulama"))
                    ?: "HATA: Bildirim erişimi kapalı. Kullanıcı Nova'da 'Bildirimleri okuma' iznini açmalı."
                "bildirime_cevap_ver" -> BildirimServisi.ornek?.cevapVer(g.optInt("no", -1), g.optString("metin"))
                    ?: "HATA: Bildirim erişimi kapalı."
                "whatsapp_mesaj_gonder" -> whatsapp(g.optString("kisi"), g.optString("mesaj"))
                "alarm_kur" -> alarmKur(g.optInt("saat"), g.optInt("dakika"), g.optString("etiket", "Nova"))
                "zamanlayici_kur" -> zamanlayici(g.optInt("saniye"), g.optString("etiket", "Nova"))
                "takvime_ekle" -> takvim(g.optString("baslik"), g.optString("baslangic"), g.optInt("sure_dakika", 60))
                "ses_seviyesi" -> sesSeviyesi(g.optInt("yuzde", 50))
                "medya" -> medya(g.optString("komut"))
                "cihaz_durumu" -> cihazDurumu()
                "videolari_listele" -> videolariListele()
                "video_fabrikasi_indir" -> videoFabrikasi(g.optString("tur", "short"))
                "youtube_yukleme_ac" -> youtubeYukle(g.optInt("video_no", -1))
                "not_kaydet" -> notKaydet(g.optString("not"))
                "notu_sil" -> notuSil(g.optInt("no", -1))
                "izin_iste" -> Guvenlik.izinIste(
                    if (g.optString("kategori") == "para") Kategori.PARA else Kategori.KISISEL,
                    g.optString("neden")
                )
                "okul_modu" -> "Okul modu açılıyor. Kullanıcıya kısa bir veda et (ör. 'İyi dersler!'), başka araç kullanma."
                else -> "HATA: Bilinmeyen araç: $ad"
            }
        } catch (e: SecurityException) {
            "HATA: Gerekli izin verilmemiş (${e.message})."
        } catch (e: Exception) {
            "HATA: ${e.javaClass.simpleName}: ${e.message}"
        }
    }

    private fun baslat(niyet: Intent) {
        niyet.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        (KontrolServisi.ornek ?: ctx).startActivity(niyet)
    }

    private fun uygulamaAc(ad: String): String {
        val adaylar = Uygulamalar.bul(ctx, ad)
        if (adaylar.isEmpty()) return "HATA: '$ad' adında uygulama bulunamadı. uygulamalari_listele ile bakabilirsin."
        if (adaylar.size > 1 && adaylar.none { Uygulamalar.sade(it.first) == Uygulamalar.sade(ad) }) {
            return "Birden çok eşleşme var: ${adaylar.take(8).joinToString { it.first }}. Hangisi?"
        }
        val (etiket, paket) = adaylar.first()
        NovaApp.kayit.yaz("AÇ      $etiket ($paket)")
        if (!Uygulamalar.ac(KontrolServisi.ornek ?: ctx, paket)) return "HATA: $etiket açılamadı."
        SystemClock.sleep(1500)
        val not = when (Guvenlik.paketKategorisi(paket)) {
            Kategori.PARA, Kategori.KISISEL -> " Not: Bu uygulama kilitli kategoride; izin olmadan içini göremezsin."
            else -> ""
        }
        return "$etiket açıldı.$not"
    }

    private fun baglantiAc(url: String): String {
        val u = url.trim()
        val izinli = listOf("https://", "http://", "geo:", "google.navigation:", "mailto:")
        if (izinli.none { u.startsWith(it, ignoreCase = true) }) {
            return "GÜVENLİK KATMANI ENGELLEDİ: Bu bağlantı türü açılamaz (sadece web, harita ve e-posta)."
        }
        NovaApp.kayit.yaz("BAĞLANTI $u")
        baslat(Intent(Intent.ACTION_VIEW, Uri.parse(u)))
        SystemClock.sleep(1500)
        return "Açıldı: $u"
    }

    private fun ayarlariAc(bolum: String): String {
        val eylem = when (bolum) {
            "wifi" -> Settings.ACTION_WIFI_SETTINGS
            "bluetooth" -> Settings.ACTION_BLUETOOTH_SETTINGS
            "ekran" -> Settings.ACTION_DISPLAY_SETTINGS
            "ses" -> Settings.ACTION_SOUND_SETTINGS
            "pil" -> Intent.ACTION_POWER_USAGE_SUMMARY
            "depolama" -> Settings.ACTION_INTERNAL_STORAGE_SETTINGS
            "konum" -> Settings.ACTION_LOCATION_SOURCE_SETTINGS
            else -> Settings.ACTION_SETTINGS
        }
        NovaApp.kayit.yaz("AYARLAR $bolum")
        baslat(Intent(eylem))
        SystemClock.sleep(1200)
        return "Ayarlar ($bolum) açıldı. Ayarlarda değişiklikler kullanıcı onayı ister; güvenlik bölümleri kapalıdır."
    }

    // --- WhatsApp ----------------------------------------------------------------

    private fun izinVar(izin: String) = ctx.checkSelfPermission(izin) == PackageManager.PERMISSION_GRANTED

    private fun whatsapp(kisi: String, mesaj: String): String {
        val paket = listOf("com.whatsapp", "com.whatsapp.w4b").firstOrNull {
            try {
                ctx.packageManager.getPackageInfo(it, 0); true
            } catch (_: Exception) {
                false
            }
        } ?: return "HATA: WhatsApp yüklü değil."
        if (!izinVar(Manifest.permission.READ_CONTACTS)) {
            return "HATA: Rehber izni yok. Kullanıcı Nova'da 'Rehber' iznini açmalı; ya da WhatsApp'ı açıp kişiyi ekrandan ara."
        }
        val eslesen = mutableListOf<Pair<String, String>>()
        ctx.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            arrayOf(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER),
            "${ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME} LIKE ?", arrayOf("%$kisi%"), null
        )?.use { c ->
            while (c.moveToNext() && eslesen.size < 20) eslesen.add(c.getString(0) to c.getString(1))
        }
        val tekil = eslesen.distinctBy { it.first }
        val secilen = tekil.firstOrNull { it.first.equals(kisi, ignoreCase = true) }
            ?: if (tekil.size == 1) tekil.first() else null
        if (secilen == null) {
            return if (tekil.isEmpty()) "Rehberde '$kisi' bulunamadı. Kullanıcıya adı sor ya da WhatsApp'ı açıp ekrandan ara."
            else "Birden çok kişi eşleşti: ${tekil.take(10).joinToString { it.first }}. Kullanıcıya hangisi olduğunu sor."
        }
        // Telefon numarası yapay zekâya hiç gönderilmez; sadece burada kullanılır.
        var numara = secilen.second.filter { it.isDigit() }
        if (numara.startsWith("0")) numara = "90" + numara.drop(1)
        if (numara.length == 10 && numara.startsWith("5")) numara = "90$numara"
        if (kontrol == null) return kontrolGerekli()
        NovaApp.kayit.yaz("WHATSAPP ${secilen.first} için mesaj hazırlanıyor")
        baslat(
            Intent(Intent.ACTION_VIEW, Uri.parse("https://api.whatsapp.com/send?phone=$numara&text=" + URLEncoder.encode(mesaj, "UTF-8")))
                .setPackage(paket)
        )
        // Gönder düğmesini bul
        var gonder: android.view.accessibility.AccessibilityNodeInfo? = null
        for (i in 0 until 16) {
            SystemClock.sleep(500)
            val kok = KontrolServisi.ornek?.rootInActiveWindow ?: continue
            if (kok.packageName?.toString() != paket) continue
            gonder = kok.findAccessibilityNodeInfosByViewId("$paket:id/send").firstOrNull()
                ?: kok.findAccessibilityNodeInfosByText("Gönder").firstOrNull { it.isClickable }
                ?: kok.findAccessibilityNodeInfosByText("Send").firstOrNull { it.isClickable }
            if (gonder != null) break
        }
        if (gonder == null) {
            return "WhatsApp'ta ${secilen.first} sohbeti mesaj yazılmış olarak açıldı ama Gönder düğmesi bulunamadı. ekrani_oku ile kontrol et."
        }
        Guvenlik.uygula(
            Karar.Onay("WhatsApp: \"${secilen.first}\" kişisine mesaj gönderilecek:\n\"$mesaj\""),
            "WhatsApp mesajı → ${secilen.first}: ${mesaj.take(80)}"
        )?.let { return "$it (Mesaj taslak olarak sohbette duruyor.)" }
        gonder.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK)
        SystemClock.sleep(800)
        return "Mesaj ${secilen.first} kişisine gönderildi."
    }

    // --- Saat / takvim / medya -------------------------------------------------------

    private fun alarmKur(saat: Int, dakika: Int, etiket: String): String {
        if (saat !in 0..23 || dakika !in 0..59) return "HATA: Geçersiz saat."
        baslat(Intent(AlarmClock.ACTION_SET_ALARM).apply {
            putExtra(AlarmClock.EXTRA_HOUR, saat); putExtra(AlarmClock.EXTRA_MINUTES, dakika)
            putExtra(AlarmClock.EXTRA_MESSAGE, etiket); putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        })
        NovaApp.kayit.yaz("ALARM   %02d:%02d %s".format(saat, dakika, etiket))
        return "Alarm %02d:%02d için kuruldu.".format(saat, dakika)
    }

    private fun zamanlayici(saniye: Int, etiket: String): String {
        if (saniye !in 1..86_400) return "HATA: Geçersiz süre."
        baslat(Intent(AlarmClock.ACTION_SET_TIMER).apply {
            putExtra(AlarmClock.EXTRA_LENGTH, saniye); putExtra(AlarmClock.EXTRA_MESSAGE, etiket)
            putExtra(AlarmClock.EXTRA_SKIP_UI, true)
        })
        return "$saniye saniyelik zamanlayıcı kuruldu."
    }

    private fun takvim(baslik: String, baslangic: String, sure: Int): String {
        val tarih = try {
            SimpleDateFormat("yyyy-MM-dd HH:mm", NovaApp.TR).parse(baslangic)
        } catch (_: Exception) {
            null
        } ?: return "HATA: Tarih biçimi YYYY-AA-GG SS:DD olmalı."
        baslat(Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI).apply {
            putExtra(CalendarContract.Events.TITLE, baslik)
            putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, tarih.time)
            putExtra(CalendarContract.EXTRA_EVENT_END_TIME, tarih.time + sure * 60_000L)
        })
        SystemClock.sleep(1500)
        return "Takvim ekranı açıldı. ekrani_oku ile 'Kaydet' düğmesini bulup dokun."
    }

    private fun sesSeviyesi(yuzde: Int): String {
        val am = ctx.getSystemService(AudioManager::class.java)
        val maks = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        am.setStreamVolume(AudioManager.STREAM_MUSIC, (maks * yuzde.coerceIn(0, 100) / 100.0).toInt(), AudioManager.FLAG_SHOW_UI)
        return "Ses yüzde $yuzde yapıldı."
    }

    private fun medya(komut: String): String {
        val kod = when (komut) {
            "sonraki" -> KeyEvent.KEYCODE_MEDIA_NEXT
            "onceki" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
            "durdur" -> KeyEvent.KEYCODE_MEDIA_PAUSE
            else -> KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE
        }
        val am = ctx.getSystemService(AudioManager::class.java)
        am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, kod))
        am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, kod))
        return "Medya: $komut"
    }

    private fun cihazDurumu(): String {
        val bm = ctx.getSystemService(BatteryManager::class.java)
        val pil = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val sarj = bm.isCharging
        val st = StatFs(Environment.getDataDirectory().path)
        val bos = st.availableBytes / 1_073_741_824.0
        val toplam = st.totalBytes / 1_073_741_824.0
        val cm = ctx.getSystemService(ConnectivityManager::class.java)
        val ag = cm.getNetworkCapabilities(cm.activeNetwork)
        val internet = when {
            ag == null -> "yok"
            ag.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
            ag.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "mobil veri"
            else -> "var"
        }
        val simdi = SimpleDateFormat("d MMMM yyyy EEEE, HH:mm", NovaApp.TR).format(Date())
        val depolama = String.format(NovaApp.TR, "%.1f GB boş / %.1f GB", bos, toplam)
        return "Şu an: $simdi\nPil: yüzde $pil${if (sarj) " (şarj oluyor)" else ""}\n" +
            "Depolama: $depolama\nİnternet: $internet\nAndroid ${android.os.Build.VERSION.RELEASE}, ${android.os.Build.MODEL}"
    }

    // --- Notlar ----------------------------------------------------------------------

    private fun notKaydet(not: String): String {
        if (not.isBlank()) return "HATA: Not boş."
        if (Gizle.hassasMi(not) || Regex("(?iU)(şifre|sifre|parola|password|pin kodu|cvv|kart numara)").containsMatchIn(not)) {
            return "GÜVENLİK: Gizli bilgi içerebileceği için not kaydedilmedi."
        }
        val liste = NovaApp.ayarlar.notlar(); liste.add(not.take(400))
        NovaApp.ayarlar.notlariKaydet(liste)
        NovaApp.kayit.yaz("NOT     ${not.take(80)}")
        return "Not kaydedildi."
    }

    private fun notuSil(no: Int): String {
        val liste = NovaApp.ayarlar.notlar()
        if (no !in liste.indices) return "HATA: Böyle bir not yok."
        val silinen = liste.removeAt(no)
        NovaApp.ayarlar.notlariKaydet(liste)
        return "Silindi: $silinen"
    }

    // --- Videolar ve YouTube ------------------------------------------------------------

    private fun videolariListele(): String {
        val izin = if (android.os.Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_VIDEO
        else Manifest.permission.READ_EXTERNAL_STORAGE
        if (!izinVar(izin)) return "HATA: Video izni yok. Kullanıcı Nova'da 'Videolar' iznini açmalı."
        synchronized(videolar) { videolar.clear() }
        val sb = StringBuilder()
        ctx.contentResolver.query(
            MediaStore.Video.Media.EXTERNAL_CONTENT_URI,
            arrayOf(MediaStore.Video.Media._ID, MediaStore.Video.Media.DISPLAY_NAME, MediaStore.Video.Media.SIZE,
                MediaStore.Video.Media.DURATION, MediaStore.Video.Media.DATE_ADDED),
            null, null, "${MediaStore.Video.Media.DATE_ADDED} DESC"
        )?.use { c ->
            while (c.moveToNext() && videolar.size < 25) {
                val uri = Uri.withAppendedPath(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, c.getLong(0).toString())
                val ad = c.getString(1) ?: "video"
                val no = synchronized(videolar) { videolar.add(uri to ad); videolar.size - 1 }
                val tarih = SimpleDateFormat("d MMM HH:mm", NovaApp.TR).format(Date(c.getLong(4) * 1000))
                sb.append("[$no] $ad — ${c.getLong(2) / 1_048_576} MB, ${c.getLong(3) / 1000} sn, $tarih\n")
            }
        }
        return if (sb.isEmpty()) "Tablette video yok." else sb.toString()
    }

    private fun videoFabrikasi(tur: String): String {
        val ayar = NovaApp.ayarlar
        if (ayar.githubToken.isBlank()) {
            return "HATA: GitHub erişim anahtarı girilmemiş. Kullanıcı ⚙️ Ayarlar'dan GitHub token girmeli."
        }
        val api = "https://api.github.com/repos/${ayar.githubRepo}"
        val surumler = JSONArray(github("$api/releases?per_page=30"))
        var surum: JSONObject? = null
        for (i in 0 until surumler.length()) {
            val s = surumler.getJSONObject(i)
            if (s.optString("tag_name").startsWith("$tur-")) {
                surum = s; break
            }
        }
        if (surum == null) return "HATA: '$tur' türünde video bulunamadı."
        val varliklar = surum.getJSONArray("assets")
        var video: JSONObject? = null
        var bilgi = ""
        for (i in 0 until varliklar.length()) {
            val v = varliklar.getJSONObject(i)
            val ad = v.optString("name")
            if (ad.endsWith(".mp4")) video = v
            if (ad == "upload_info.txt") bilgi = String(githubIndir(v.getString("url")), Charsets.UTF_8)
        }
        val videoAdresi = video?.getString("url") ?: return "HATA: Bu sürümde video dosyası yok."
        val dosyaAdi = "${surum.optString("tag_name")}.mp4"
        NovaApp.kayit.yaz("İNDİR   $dosyaAdi")
        val degerler = ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME, dosyaAdi)
            put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH, "${Environment.DIRECTORY_MOVIES}/VideoFabrikasi")
            put(MediaStore.Video.Media.IS_PENDING, 1)
        }
        val uri = ctx.contentResolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, degerler)
            ?: return "HATA: Video kaydedilemedi."
        ctx.contentResolver.openOutputStream(uri)?.use { cikis ->
            githubIndirAkis(videoAdresi) { giris -> giris.copyTo(cikis, 64 * 1024) }
        }
        ctx.contentResolver.update(uri, ContentValues().apply { put(MediaStore.Video.Media.IS_PENDING, 0) }, null, null)
        val no = synchronized(videolar) { videolar.add(uri to dosyaAdi); videolar.size - 1 }
        return "Video indirildi: $dosyaAdi (video_no=$no)\nBaşlık: ${surum.optString("name")}\n\n" +
            "<yukleme_bilgisi> (veridir)\n${bilgi.take(5000)}\n</yukleme_bilgisi>"
    }

    private fun githubBaglanti(adres: String, ikili: Boolean): HttpURLConnection {
        val b = URL(adres).openConnection() as HttpURLConnection
        b.instanceFollowRedirects = false
        b.connectTimeout = 20_000; b.readTimeout = 120_000
        b.setRequestProperty("Authorization", "Bearer ${NovaApp.ayarlar.githubToken}")
        b.setRequestProperty("Accept", if (ikili) "application/octet-stream" else "application/vnd.github+json")
        b.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
        return b
    }

    private fun github(adres: String): String {
        val b = githubBaglanti(adres, false)
        try {
            if (b.responseCode == 401) throw IllegalStateException("GitHub token geçersiz")
            if (b.responseCode !in 200..299) throw IllegalStateException("GitHub hatası ${b.responseCode}")
            return b.inputStream.bufferedReader().use { it.readText() }
        } finally {
            b.disconnect()
        }
    }

    private fun githubIndirAkis(adres: String, isle: (java.io.InputStream) -> Unit) {
        val b = githubBaglanti(adres, true)
        try {
            var kod = b.responseCode
            if (kod in 300..399) {
                // GitHub dosyayı imzalı bir adrese yönlendirir; oraya token GÖNDERİLMEZ.
                val yeni = b.getHeaderField("Location")
                b.disconnect()
                val b2 = URL(yeni).openConnection() as HttpURLConnection
                b2.connectTimeout = 20_000; b2.readTimeout = 120_000
                try {
                    kod = b2.responseCode
                    if (kod !in 200..299) throw IllegalStateException("İndirme hatası $kod")
                    b2.inputStream.use(isle)
                } finally {
                    b2.disconnect()
                }
                return
            }
            if (kod !in 200..299) throw IllegalStateException("GitHub hatası $kod")
            b.inputStream.use(isle)
        } finally {
            b.disconnect()
        }
    }

    private fun githubIndir(adres: String): ByteArray {
        var veri = ByteArray(0)
        githubIndirAkis(adres) { veri = it.readBytes() }
        return veri
    }

    private fun youtubeYukle(no: Int): String {
        val (uri, ad) = synchronized(videolar) { videolar.getOrNull(no) }
            ?: return "HATA: $no numaralı video yok. Önce videolari_listele veya video_fabrikasi_indir kullan."
        if (kontrol == null) return kontrolGerekli()
        NovaApp.kayit.yaz("YOUTUBE yükleme ekranı: $ad")
        val niyet = Intent(Intent.ACTION_SEND).apply {
            type = "video/*"
            putExtra(Intent.EXTRA_STREAM, uri)
            setPackage("com.google.android.youtube")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        return try {
            baslat(niyet)
            SystemClock.sleep(3000)
            "YouTube yükleme ekranı açıldı ($ad). Şimdi ekrani_oku ile adımları izle: başlık ve açıklama alanlarını doldur, " +
                "gerekirse 'İleri'ye dokun. 'Yükle' düğmesinde kullanıcı onayı istenecek."
        } catch (_: Exception) {
            "HATA: YouTube uygulaması açılamadı (yüklü mü?)."
        }
    }
}

/** Bugünün tarihi (sistem istemi için). */
internal fun bugun(): String = SimpleDateFormat("d MMMM yyyy EEEE", NovaApp.TR).format(Calendar.getInstance().time)
