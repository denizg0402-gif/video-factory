package com.nova.asistan

import android.Manifest
import android.app.Notification
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.speech.SpeechRecognizer
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Nova'nın arka planda çalışan kısmı. Uygulama simgesine dokununca başlar; tablette başka
 * uygulamalar açıkken de çalışmaya, dinlemeye ve konuşmaya devam eder.
 */
class AsistanServisi : Service(), Ajan.Dinleyici, SesYoneticisi.Dinleyici {

    interface Arayuz {
        fun mesajEklendi(rol: String, metin: String)
        fun durumDegisti(d: Durum, aciklama: String)
        fun okulModuAcildi()
    }

    companion object {
        @Volatile
        var ornek: AsistanServisi? = null
        val arayuzler = CopyOnWriteArrayList<Arayuz>()
        val gecmis = CopyOnWriteArrayList<Pair<String, String>>()

        fun gecmisEkle(rol: String, metin: String) {
            gecmis.add(rol to metin)
            while (gecmis.size > 200) gecmis.removeAt(0)
        }
        private const val BILDIRIM_NO = 7
        const val EYLEM_OKUL = "okul"
        const val EYLEM_KAPAT = "kapat"
        const val EYLEM_DUR = "dur"

        fun baslat(ctx: Context) {
            if (NovaApp.ayarlar.okulModu) return
            ctx.startForegroundService(Intent(ctx, AsistanServisi::class.java))
        }

        // Sadece doğrudan komutlar; "okul modu nedir" gibi sorular yapay zekâya gider.
        private val OKUL_IFADESI = Regex(
            "(?iU)^\\s*(nova\\W*)?(okul modu(nu)?( aç| açılsın| lütfen)?|okul moduna (geç|gir|al)\\w*|okul moduna geçiyorum)\\W*$"
        )
        private val VEDA_IFADESI = Regex("(?iU)^(görüşürüz|görüşmeyi (bitir|kapat)|sesli görüşmeyi (bitir|kapat)|tamam bu kadar|kapat|sus|teşekkürler bu kadar)[.!]?$")
        private val EVET = Regex("(?iU)\\b(evet|olur|tamam|onaylıyorum|izin veriyorum|gönder|yap|tabii|peki)\\b")
        private val HAYIR = Regex("(?iU)\\b(hayır|iptal|vazgeç|dur|yapma|gönderme|istemiyorum)\\b")
    }

    lateinit var ajan: Ajan
        private set
    private lateinit var ses: SesYoneticisi

    var sesliGorusme = false
        private set
    var durum = Durum.HAZIR
        private set
    private var sonMesajSesli = false
    private var sessizSayac = 0
    private var konusmaSonrasi: (() -> Unit)? = null
    private var onayBekleniyor = false
    private var kapaniyor = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ornek = this
        ajan = Ajan(this, this)
        ses = SesYoneticisi(this, this)
        onPlanaGec()
        KontrolServisi.ornek?.balonuGoster()
        NovaApp.kayit.yaz("BAŞLADI Nova")
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (NovaApp.ayarlar.okulModu) {
            kapan(); return START_NOT_STICKY
        }
        when (intent?.action) {
            EYLEM_OKUL -> okulModunaGir()
            EYLEM_KAPAT -> kapan()
            EYLEM_DUR -> durdur()
        }
        // Sistem servisi öldürürse kendiliğinden yeniden başlamaz.
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        ornek = null
        try {
            ses.kapat()
        } catch (_: Exception) {
        }
        ajan.kapat()
        KontrolServisi.ornek?.balonuGizle()
        super.onDestroy()
    }

    /** Ön plan servisi bildirimini (mikrofon izni varsa mikrofon türüyle) gösterir. */
    fun onPlanaGec() {
        val acIntent = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE
        )
        fun eylem(ad: String, yazi: String) = Notification.Action.Builder(
            null, yazi,
            PendingIntent.getService(this, ad.hashCode(), Intent(this, AsistanServisi::class.java).setAction(ad), PendingIntent.FLAG_IMMUTABLE)
        ).build()
        val bildirim = Notification.Builder(this, NovaApp.KANAL)
            .setSmallIcon(R.drawable.ic_on_plan)
            .setContentTitle("Nova hazır")
            .setContentText("Balona dokun ya da Nova'yı aç. 📚 ile okul moduna geçebilirsin.")
            .setContentIntent(acIntent)
            .setOngoing(true)
            .addAction(eylem(EYLEM_OKUL, "📚 Okul modu"))
            .addAction(eylem(EYLEM_KAPAT, "Kapat"))
            .build()
        val mikrofon = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                var tur = ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
                if (mikrofon) tur = tur or ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                startForeground(BILDIRIM_NO, bildirim, tur)
            } else if (Build.VERSION.SDK_INT >= 30 && mikrofon) {
                startForeground(BILDIRIM_NO, bildirim, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
            } else {
                startForeground(BILDIRIM_NO, bildirim)
            }
        } catch (e: Exception) {
            NovaApp.kayit.yaz("HATA    ön plan servisi: ${e.message}")
        }
    }

    // ------------------------------------------------------------------ kullanıcıdan gelenler

    fun kullaniciMesaji(metin: String, sesli: Boolean) {
        if (NovaApp.ayarlar.okulModu || kapaniyor) return
        val temiz = metin.trim()
        if (temiz.isEmpty()) return
        if (OKUL_IFADESI.matches(temiz)) {
            yayinla("kullanici", temiz)
            okulModunaGir(); return
        }
        if (sesli && sesliGorusme && VEDA_IFADESI.matches(temiz)) {
            yayinla("kullanici", temiz)
            sesliGorusmeBitir("Görüşürüz!"); return
        }
        if (ajan.calisiyor) {
            yayinla("sistem", "Hâlâ önceki işin üzerindeyim. Durdurmak için ⏹ veya balona dokun."); return
        }
        sonMesajSesli = sesli
        yayinla("kullanici", temiz)
        durumuAyarla(Durum.DUSUNUYOR, "Düşünüyorum…")
        ajan.gonder(temiz, sesli)
    }

    fun sesliGorusmeBaslat() {
        if (NovaApp.ayarlar.okulModu) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            yayinla("sistem", "Sesli görüşme için mikrofon iznini açmalısın."); return
        }
        sesliGorusme = true
        sessizSayac = 0
        yayinla("sistem", "🎤 Sesli görüşme başladı. Bitirmek için \"görüşürüz\" de veya 🎤'ye tekrar dokun.")
        konusmaSonrasi = { ses.dinle() }
        ses.konus("Dinliyorum.")
    }

    fun sesliGorusmeBitir(veda: String? = null) {
        sesliGorusme = false
        ses.dinlemeyiDurdur()
        konusmaSonrasi = null
        if (veda != null) ses.konus(veda) else ses.sustur()
        yayinla("sistem", "Sesli görüşme bitti.")
        durumuAyarla(Durum.HAZIR, "Hazır")
    }

    /** Ekrandaki Nova balonuna dokunulunca. */
    fun balonaTiklandi() {
        when {
            ses.konusuyor -> ses.sustur()
            ajan.calisiyor && !onayBekleniyor -> durdur()
            sesliGorusme -> sesliGorusmeBitir()
            else -> {
                // Bas-konuş: bir kere dinle, cevabı sesli ver.
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                    startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return
                }
                ses.dinle()
            }
        }
    }

    fun durdur() {
        ajan.iptal()
        ses.sustur()
        ses.dinlemeyiDurdur()
    }

    fun yeniSohbet() {
        ajan.sifirla()
        yayinla("sistem", "Yeni sohbet başladı.")
    }

    // ------------------------------------------------------------------ okul modu

    fun okulModunaGir() {
        if (kapaniyor) return
        NovaApp.ayarlar.okulModu = true
        NovaApp.ayarlar.izinleriKaldir()
        NovaApp.kayit.yaz("OKUL MODU açıldı")
        ajan.iptal()
        sesliGorusme = false
        ses.dinlemeyiDurdur()
        KontrolServisi.ornek?.balonuGizle()
        KontrolServisi.ornek?.onayKapat()
        yayinla("sistem", "📚 Okul modu açıldı. Nova uyuyor; uygulama simgesine dokunana kadar uyanmayacak.")
        arayuzler.forEach { it.okulModuAcildi() }
        kapaniyor = true
        konusmaSonrasi = { kapan() }
        ses.konus("Okul modu açıldı. İyi dersler!")
        NovaApp.ana.postDelayed({ kapan() }, 6_000)
    }

    private fun kapan() {
        kapaniyor = true
        try {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } catch (_: Exception) {
        }
        stopSelf()
    }

    // ------------------------------------------------------------------ onay (sesli)

    fun sesliOnay(soru: String, sadeceDokunma: Boolean, cevap: (Boolean) -> Unit) {
        onayBekleniyor = true
        if (!(sesliGorusme || sonMesajSesli)) return
        if (sadeceDokunma) {
            ses.konus("Bunun için ekrandaki kutudan dokunarak izin vermen gerekiyor. $soru")
            return
        }
        konusmaSonrasi = {
            ses.tekSeferlik = { duyulan ->
                when {
                    duyulan == null -> {}
                    HAYIR.containsMatchIn(duyulan) -> cevap(false)
                    EVET.containsMatchIn(duyulan) -> cevap(true)
                }
            }
            ses.dinle()
        }
        ses.konus("$soru. Onaylıyor musun? Evet ya da hayır de.")
    }

    fun onayBitti() {
        onayBekleniyor = false
        ses.tekSeferlik = null
        ses.dinlemeyiDurdur()
        durumuAyarla(if (ajan.calisiyor) Durum.DUSUNUYOR else Durum.HAZIR, "")
    }

    // ------------------------------------------------------------------ Ajan.Dinleyici

    override fun asistanMetni(metin: String) {
        NovaApp.ana.post {
            yayinla("asistan", metin)
            if (sesliGorusme || sonMesajSesli || NovaApp.ayarlar.sesliCevap) ses.konus(metin)
        }
    }

    override fun aracKullaniliyor(aciklama: String) {
        NovaApp.ana.post { if (!ses.konusuyor) durumuAyarla(Durum.DUSUNUYOR, aciklama) }
    }

    override fun hata(mesaj: String) {
        NovaApp.ana.post {
            yayinla("sistem", mesaj)
            if (sesliGorusme) ses.konus(mesaj)
        }
    }

    override fun turBitti(okulModuIstendi: Boolean) {
        NovaApp.ana.post {
            if (okulModuIstendi) {
                okulModunaGir(); return@post
            }
            sonMesajSesli = sonMesajSesli && ses.konusuyor
            if (!ses.konusuyor) {
                if (sesliGorusme) ses.dinle() else durumuAyarla(Durum.HAZIR, "Hazır")
            }
        }
    }

    // ------------------------------------------------------------------ SesYoneticisi.Dinleyici

    override fun duyuldu(metin: String) {
        sessizSayac = 0
        kullaniciMesaji(metin, true)
    }

    override fun duyulamadi(hataKodu: Int) {
        when {
            hataKodu == -1 -> {
                yayinla("sistem", "Bu tablette konuşma tanıma yok. Google uygulamasını yükleyip güncelle.")
                sesliGorusme = false
                durumuAyarla(Durum.HAZIR, "Hazır")
            }
            !sesliGorusme -> durumuAyarla(Durum.HAZIR, "Hazır")
            hataKodu == SpeechRecognizer.ERROR_NO_MATCH || hataKodu == SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> {
                sessizSayac++
                if (sessizSayac >= 3) sesliGorusmeBitir("Sesini duyamıyorum, sesli görüşmeyi kapatıyorum. İstediğinde balona dokun.")
                else ses.dinle()
            }
            hataKodu == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> {
                yayinla("sistem", "Mikrofon izni yok.")
                sesliGorusmeBitir()
            }
            else -> {
                sessizSayac++
                if (sessizSayac >= 4) sesliGorusmeBitir("Mikrofonda bir sorun var, sesli görüşmeyi kapatıyorum.")
                else NovaApp.ana.postDelayed({ if (sesliGorusme && !ajan.calisiyor) ses.dinle() }, 800)
            }
        }
    }

    override fun konusmaBitti() {
        val sonraki = konusmaSonrasi
        konusmaSonrasi = null
        if (sonraki != null) {
            sonraki(); return
        }
        if (sesliGorusme && !ajan.calisiyor && !onayBekleniyor) ses.dinle()
        else durumuAyarla(if (ajan.calisiyor) Durum.DUSUNUYOR else Durum.HAZIR, "")
    }

    override fun sesDurumu(d: Durum) {
        durumuAyarla(d, d.yazi)
    }

    // ------------------------------------------------------------------ yardımcılar

    private fun durumuAyarla(d: Durum, aciklama: String) {
        durum = d
        KontrolServisi.ornek?.balonDurumu(d)
        val yazi = aciklama.ifBlank { d.yazi }
        arayuzler.forEach { it.durumDegisti(d, yazi) }
    }

    private fun yayinla(rol: String, metin: String) {
        NovaApp.ana.post {
            gecmisEkle(rol, metin)
            arayuzler.forEach { it.mesajEklendi(rol, metin) }
        }
    }
}
