package com.nova.asistan

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONArray
import java.io.File
import java.io.PrintWriter
import java.io.StringWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class NovaApp : Application() {
    override fun onCreate() {
        super.onCreate()
        ornek = this
        kayit = IslemKaydi(File(filesDir, "islem_kaydi.txt"))
        cokmeYakalayici()
        ayarlar = Ayarlar(this)
        hafiza = Hafiza(File(filesDir, "hafiza"))
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(KANAL, "Nova asistan", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Nova çalışırken gösterilen bildirim"
            }
        )
        nm.createNotificationChannel(
            NotificationChannel(KANAL_UYARI, "Hatırlatmalar ve güncellemeler", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "Nova'nın hatırlatmaları ve güncelleme bildirimleri"
            }
        )
        // Eski sürümdeki notlar hafızaya taşınır (bir kerelik).
        try {
            val notlar = ayarlar.eskiNotlar()
            if (notlar.isNotEmpty()) {
                hafiza.eskiNotlariTasi(notlar)
                ayarlar.eskiNotlariSil()
            }
        } catch (e: Exception) {
            kayit.hata("Notlar taşınamadı", e)
        }
    }

    /** Beklenmeyen bir çökme olursa ayrıntıyı kaydeder; Nova bir sonraki açılışta gösterir. */
    private fun cokmeYakalayici() {
        val onceki = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { is_, e ->
            try {
                val sw = StringWriter()
                e.printStackTrace(PrintWriter(sw))
                val surum = try {
                    packageManager.getPackageInfo(packageName, 0).versionName
                } catch (_: Exception) {
                    "?"
                }
                File(filesDir, CokmeRaporu.DOSYA).writeText(
                    "Nova $surum — ${SimpleDateFormat("dd.MM.yyyy HH:mm:ss", TR).format(Date())}\n" +
                        "İş parçacığı: ${is_.name}\n${sw.toString().take(12_000)}"
                )
                kayit.yaz("ÇÖKME   ${e.javaClass.simpleName}: ${e.message}")
            } catch (_: Throwable) {
            }
            onceki?.uncaughtException(is_, e)
        }
    }

    companion object {
        const val KANAL = "nova_servis"
        const val KANAL_UYARI = "nova_uyari"
        lateinit var ornek: NovaApp
        lateinit var ayarlar: Ayarlar
        lateinit var kayit: IslemKaydi
        lateinit var hafiza: Hafiza
        val ana = Handler(Looper.getMainLooper())
        val TR: Locale = Locale("tr", "TR")
    }
}

object CokmeRaporu {
    const val DOSYA = "son_cokme.txt"
    fun oku(ctx: Context): String? = File(ctx.filesDir, DOSYA).takeIf { it.isFile }?.readText()
    fun sil(ctx: Context) {
        File(ctx.filesDir, DOSYA).delete()
    }
}

enum class Durum(val renk: Int, val yazi: String) {
    HAZIR(0xFF7C5CFF.toInt(), "Hazır"),
    DINLIYOR(0xFFFF4D6D.toInt(), "Dinliyorum…"),
    DUSUNUYOR(0xFFFFB020.toInt(), "Düşünüyorum…"),
    KONUSUYOR(0xFF2ECC71.toInt(), "Konuşuyor…"),
}

class Ayarlar(context: Context) {
    private val p = context.getSharedPreferences("nova", Context.MODE_PRIVATE)

    private fun gizliOku(ad: String): String {
        val saklanan = p.getString(ad, "") ?: ""
        val acik = Gizli.coz(saklanan)
        // Eski sürümden kalan şifresiz değer varsa şifreleyip yeniden kaydet.
        if (saklanan.isNotEmpty() && !Gizli.sifreliMi(saklanan)) gizliYaz(ad, acik)
        return acik
    }

    private fun gizliYaz(ad: String, deger: String) {
        val v = deger.trim()
        val saklanacak = try {
            Gizli.sifrele(v)
        } catch (e: Exception) {
            NovaApp.kayit.hata("Şifreleme yapılamadı", e); v
        }
        p.edit().putString(ad, saklanacak).apply()
    }

    var apiAnahtari: String
        get() = gizliOku("api")
        set(v) = gizliYaz("api", v)

    var githubToken: String
        get() = gizliOku("gh_token")
        set(v) = gizliYaz("gh_token", v)

    var githubRepo: String
        get() = p.getString("gh_repo", Guncelleyici.DEPO) ?: Guncelleyici.DEPO
        set(v) = p.edit().putString("gh_repo", v.trim()).apply()

    /** low | medium | high | xhigh */
    var efor: String
        get() = p.getString("efor", "high") ?: "high"
        set(v) = p.edit().putString("efor", v).apply()

    var sehir: String
        get() = p.getString("sehir", "") ?: ""
        set(v) = p.edit().putString("sehir", v.trim()).apply()

    /** Konuşma tanıma dili (BCP-47), ör. tr-TR, en-US, de-DE. */
    var konusmaDili: String
        get() = p.getString("konusma_dili", "tr-TR") ?: "tr-TR"
        set(v) = p.edit().putString("konusma_dili", v.trim()).apply()

    /** Yazılı mesajlara da sesli cevap verilsin mi */
    var sesliCevap: Boolean
        get() = p.getBoolean("sesli_cevap", false)
        set(v) = p.edit().putBoolean("sesli_cevap", v).apply()

    var otomatikGuncelle: Boolean
        get() = p.getBoolean("oto_guncelle", true)
        set(v) = p.edit().putBoolean("oto_guncelle", v).apply()

    var sonGuncellemeKontrolu: Long
        get() = p.getLong("son_guncelleme_kontrolu", 0L)
        set(v) = p.edit().putLong("son_guncelleme_kontrolu", v).apply()

    /** Servis en son açık mıydı (güncelleme sonrası yeniden başlatmak için). */
    var calisiyordu: Boolean
        get() = p.getBoolean("calisiyordu", false)
        set(v) = p.edit().putBoolean("calisiyordu", v).apply()

    /** Okul modu: açıkken Nova hiçbir şey yapmaz, simgeye dokunulana kadar uyur. */
    var okulModu: Boolean
        get() = p.getBoolean("okul_modu", false)
        set(v) {
            p.edit().putBoolean("okul_modu", v).commit()
        }

    fun izinBitis(k: Kategori): Long = p.getLong("izin_${k.name}", 0L)

    fun izinVer(k: Kategori, dakika: Int) {
        p.edit().putLong("izin_${k.name}", System.currentTimeMillis() + dakika * 60_000L).commit()
    }

    fun izinleriKaldir() {
        val e = p.edit()
        Kategori.values().forEach { e.remove("izin_${it.name}") }
        e.commit()
    }

    fun eskiNotlar(): List<String> {
        val dizi = JSONArray(p.getString("notlar", "[]"))
        return List(dizi.length()) { dizi.getString(it) }
    }

    fun eskiNotlariSil() {
        p.edit().remove("notlar").apply()
    }
}

/** Nova'nın yaptığı her işlemin kaydı (uygulamada ⚙️ → İşlem kaydı). */
class IslemKaydi(private val dosya: File) {
    private val bicim = SimpleDateFormat("dd.MM HH:mm:ss", NovaApp.TR)

    @Synchronized
    fun yaz(olay: String) {
        try {
            if (dosya.length() > 300_000) {
                dosya.writeText(dosya.readLines().takeLast(800).joinToString("\n") + "\n")
            }
            dosya.appendText("${bicim.format(Date())}  ${olay.replace('\n', ' ').take(400)}\n")
        } catch (_: Exception) {
        }
    }

    fun hata(baslik: String, e: Throwable) {
        yaz("HATA    $baslik: ${e.javaClass.simpleName}: ${e.message}")
        android.util.Log.e("Nova", baslik, e)
    }

    @Synchronized
    fun son(n: Int): String =
        if (dosya.exists()) dosya.readLines().takeLast(n).joinToString("\n") else "Henüz kayıt yok."
}
