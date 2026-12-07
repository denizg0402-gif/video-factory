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

        private const val GUNCELLEME_ARALIGI = 6 * 3600_000L

        /**
         * onPlanda: uygulama ekranı açıkken true. O zaman servis normal başlatılır (Android ön plan
         * servisi süre sınırı uygulamaz); servis kendisi ön plana geçmeyi dener. Böylece ön plan
         * bildirimi gösterilemese bile uygulama çökmez.
         */
        fun baslat(ctx: Context, onPlanda: Boolean = false) {
            if (NovaApp.ayarlar.okulModu) return
            val niyet = Intent(ctx, AsistanServisi::class.java)
            if (onPlanda) {
                try {
                    ctx.startService(niyet); return
                } catch (e: IllegalStateException) {
                    NovaApp.kayit.hata("Servis normal başlatılamadı", e)
                }
            }
            ctx.startForegroundService(niyet)
        }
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
    private var onPlanHatasi: String? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ornek = this
        ajan = Ajan(this, this)
        ses = SesYoneticisi(this, this)
        if (!onPlanaGec()) {
            if (MainActivity.gorunur == null) {
                // Ekran kapalıyken ön plana geçemeyen servis Android tarafından çökertilir; sessizce kapan.
                kapaniyor = true
                NovaApp.ana.post { stopSelf() }
            } else {
                yayinla("sistem", "⚠️ Nova arka planda başlatılamadı ($onPlanHatasi). Uygulama açıkken yine kullanabilirsin.")
            }
        }
        NovaApp.ayarlar.calisiyordu = true
        KontrolServisi.ornek?.balonuGoster()
        NovaApp.kayit.yaz("BAŞLADI Nova ${try { Guncelleyici.mevcutAd(this) } catch (_: Exception) { "" }}")
        kacirilanlariGoster()
        ajan.bakim()
        NovaApp.ana.postDelayed(guncellemeDongusu, 15_000)
    }

    /** Birkaç saatte bir yeni sürüm var mı bakar (ayarlardan kapatılabilir). */
    private val guncellemeDongusu: Runnable = object : Runnable {
        override fun run() {
            if (kapaniyor || NovaApp.ayarlar.okulModu) return
            try {
                Guncelleyici.arkaPlandaKontrol(this@AsistanServisi)
            } catch (e: Exception) {
                NovaApp.kayit.hata("Güncelleme kontrolü", e)
            }
            NovaApp.ana.postDelayed(this, GUNCELLEME_ARALIGI)
        }
    }

    /** Okul modundayken çalan hatırlatmaları gösterir. */
    fun kacirilanlariGoster() {
        val kacan = try {
            Hatirlatici.kacirilanlariAl(this)
        } catch (e: Exception) {
            NovaApp.kayit.hata("Kaçırılan hatırlatmalar", e); emptyList()
        }
        if (kacan.isNotEmpty()) {
            yayinla("sistem", "⏰ Okuldayken gelen hatırlatmalar:\n" + kacan.joinToString("\n") { "• $it" })
        }
    }

    /** Hatırlatma zamanı geldiğinde (bildirim ayrıca gösterilir). */
    fun hatirlatmaGeldi(metin: String) {
        NovaApp.ana.post {
            if (kapaniyor || NovaApp.ayarlar.okulModu) return@post
            yayinla("asistan", "⏰ Hatırlatma: $metin")
            if (sesliGorusme || NovaApp.ayarlar.sesliCevap) ses.konus("Hatırlatma: $metin")
        }
    }

    /** sesli_oku aracı: metni istenen dilde yüksek sesle okur. */
    fun sesliOku(metin: String, dil: String?) {
        NovaApp.ana.post { if (!kapaniyor) ses.konus(metin, dil) }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (NovaApp.ayarlar.okulModu) {
            kapan(); return START_NOT_STICKY
        }
        when (intent?.action) {
            EYLEM_OKUL -> okulModunaGir()
            EYLEM_KAPAT -> {
                NovaApp.ayarlar.calisiyordu = false
                kapan()
            }
            EYLEM_DUR -> durdur()
        }
        // Sistem servisi öldürürse kendiliğinden yeniden başlamaz.
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        ornek = null
        NovaApp.ana.removeCallbacks(guncellemeDongusu)
        try {
            ses.kapat()
        } catch (_: Exception) {
        }
        ajan.kapat()
        KontrolServisi.ornek?.balonuGizle()
        super.onDestroy()
    }

    /** Ön plan servisi bildirimini (mikrofon izni varsa mikrofon türüyle) gösterir. */
    fun onPlanaGec(): Boolean {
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
        // Önce mikrofonlu tür denenir; Android izin vermezse (ör. arka plandan başlatma) mikrofonsuz tür.
        val turler = mutableListOf<Int>()
        if (Build.VERSION.SDK_INT >= 34) {
            if (mikrofon) turler.add(ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE or ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
            turler.add(ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            if (mikrofon) turler.add(ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
            turler.add(0)
        }
        var sonHata: Exception? = null
        for (tur in turler) {
            try {
                startForeground(BILDIRIM_NO, bildirim, tur)
                if (sonHata != null) NovaApp.kayit.yaz("ÖN PLAN mikrofonsuz başlatıldı")
                return true
            } catch (e: Exception) {
                NovaApp.kayit.hata("Ön plan servisi (tür $tur)", e)
                sonHata = e
            }
        }
        onPlanHatasi = sonHata?.message ?: sonHata?.javaClass?.simpleName ?: "bilinmeyen"
        return false
    }

    // ------------------------------------------------------------------ kullanıcıdan gelenler

    fun kullaniciMesaji(metin: String, sesli: Boolean) {
        if (NovaApp.ayarlar.okulModu || kapaniyor) return
        val temiz = metin.trim()
        if (temiz.isEmpty()) return
        if (Komutlar.okulModu(temiz)) {
            yayinla("kullanici", temiz)
            okulModunaGir(); return
        }
        if (sesli && sesliGorusme && Komutlar.veda(temiz)) {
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
        NovaApp.ayarlar.calisiyordu = false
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
        NovaApp.ana.removeCallbacks(guncellemeDongusu)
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
                Komutlar.sesliCevap(duyulan)?.let(cevap)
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
