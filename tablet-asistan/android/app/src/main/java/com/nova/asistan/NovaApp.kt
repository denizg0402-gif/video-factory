package com.nova.asistan

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONArray
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class NovaApp : Application() {
    override fun onCreate() {
        super.onCreate()
        ornek = this
        ayarlar = Ayarlar(this)
        kayit = IslemKaydi(File(filesDir, "islem_kaydi.txt"))
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(KANAL, "Nova asistan", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Nova çalışırken gösterilen bildirim"
            }
        )
    }

    companion object {
        const val KANAL = "nova_servis"
        lateinit var ornek: NovaApp
        lateinit var ayarlar: Ayarlar
        lateinit var kayit: IslemKaydi
        val ana = Handler(Looper.getMainLooper())
        val TR: Locale = Locale("tr", "TR")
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

    var apiAnahtari: String
        get() = p.getString("api", "") ?: ""
        set(v) = p.edit().putString("api", v.trim()).apply()

    var githubToken: String
        get() = p.getString("gh_token", "") ?: ""
        set(v) = p.edit().putString("gh_token", v.trim()).apply()

    var githubRepo: String
        get() = p.getString("gh_repo", "denizg0402-gif/video-factory") ?: ""
        set(v) = p.edit().putString("gh_repo", v.trim()).apply()

    /** low | medium | high */
    var efor: String
        get() = p.getString("efor", "high") ?: "high"
        set(v) = p.edit().putString("efor", v).apply()

    var sehir: String
        get() = p.getString("sehir", "") ?: ""
        set(v) = p.edit().putString("sehir", v.trim()).apply()

    /** Yazılı mesajlara da sesli cevap verilsin mi */
    var sesliCevap: Boolean
        get() = p.getBoolean("sesli_cevap", false)
        set(v) = p.edit().putBoolean("sesli_cevap", v).apply()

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

    fun notlar(): MutableList<String> {
        val dizi = JSONArray(p.getString("notlar", "[]"))
        return MutableList(dizi.length()) { dizi.getString(it) }
    }

    fun notlariKaydet(liste: List<String>) {
        p.edit().putString("notlar", JSONArray(liste.takeLast(100)).toString()).apply()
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
