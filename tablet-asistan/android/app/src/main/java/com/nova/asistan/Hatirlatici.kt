package com.nova.asistan

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date

/**
 * HATIRLATICILAR: "Yarın 8'de ilacımı hatırlat", "20 dakika sonra fırını kontrol et".
 * Zamanı gelince bildirim gösterir. Okul modundayken bildirim göstermez; kaçırılanlar
 * kullanıcı Nova'yı tekrar açınca listelenir. Tablet yeniden başlayınca yeniden kurulur
 * (bu, Nova'yı uyandırmaz; sadece alarmları yeniden kurar).
 */
object Hatirlatici {
    private const val TERCIH = "hatirlaticilar"
    private val bicim get() = SimpleDateFormat("d MMMM EEEE HH:mm", NovaApp.TR)

    private fun prefs(ctx: Context) = ctx.getSharedPreferences(TERCIH, Context.MODE_PRIVATE)

    @Synchronized
    private fun liste(ctx: Context): MutableList<JSONObject> {
        val d = JSONArray(prefs(ctx).getString("liste", "[]"))
        return MutableList(d.length()) { d.getJSONObject(it) }
    }

    @Synchronized
    private fun kaydet(ctx: Context, l: List<JSONObject>) {
        prefs(ctx).edit().putString("liste", JSONArray(l).toString()).apply()
    }

    fun kur(ctx: Context, metin: String, zaman: Long): String {
        val simdi = System.currentTimeMillis()
        if (zaman < simdi + 30_000) return "HATA: Hatırlatma zamanı en az 1 dakika sonra olmalı."
        if (zaman > simdi + 366L * 24 * 3600 * 1000) return "HATA: En fazla 1 yıl sonrası için kurulabilir."
        val l = liste(ctx)
        if (l.size >= 100) return "HATA: Çok fazla hatırlatma var; eskilerden bazılarını sil."
        val no = (prefs(ctx).getInt("sayac", 0) + 1).also { prefs(ctx).edit().putInt("sayac", it).apply() }
        val o = JSONObject().put("no", no).put("metin", metin.take(300)).put("zaman", zaman)
        l.add(o)
        kaydet(ctx, l)
        alarmKur(ctx, o)
        NovaApp.kayit.yaz("HATIRLAT #$no ${bicim.format(Date(zaman))}: ${metin.take(60)}")
        return "Hatırlatma kuruldu: ${bicim.format(Date(zaman))} — \"$metin\""
    }

    fun listele(ctx: Context): String {
        val l = liste(ctx).sortedBy { it.getLong("zaman") }
        if (l.isEmpty()) return "Kurulu hatırlatma yok."
        return l.joinToString("\n") { "[${it.getInt("no")}] ${bicim.format(Date(it.getLong("zaman")))} — ${it.getString("metin")}" }
    }

    fun sil(ctx: Context, no: Int): String {
        val l = liste(ctx)
        val o = l.firstOrNull { it.getInt("no") == no } ?: return "HATA: $no numaralı hatırlatma yok."
        l.remove(o)
        kaydet(ctx, l)
        ctx.getSystemService(AlarmManager::class.java).cancel(niyet(ctx, no))
        return "Hatırlatma silindi: ${o.getString("metin")}"
    }

    private fun niyet(ctx: Context, no: Int): PendingIntent = PendingIntent.getBroadcast(
        ctx, 5000 + no, Intent(ctx, Alici::class.java).putExtra("no", no),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    )

    private fun alarmKur(ctx: Context, o: JSONObject) {
        val am = ctx.getSystemService(AlarmManager::class.java)
        val pi = niyet(ctx, o.getInt("no"))
        val t = o.getLong("zaman")
        val tam = Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()
        try {
            if (tam) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
        } catch (_: SecurityException) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t, pi)
        }
    }

    fun hepsiniYenidenKur(ctx: Context) {
        val simdi = System.currentTimeMillis()
        liste(ctx).forEach { o ->
            if (o.getLong("zaman") <= simdi) calindi(ctx, o.getInt("no")) else alarmKur(ctx, o)
        }
    }

    /** Okul modundayken kaçırılanlar; Nova açılınca gösterilir ve temizlenir. */
    fun kacirilanlariAl(ctx: Context): List<String> {
        val d = JSONArray(prefs(ctx).getString("kacirilan", "[]"))
        prefs(ctx).edit().remove("kacirilan").apply()
        return List(d.length()) { d.getString(it) }
    }

    private fun calindi(ctx: Context, no: Int) {
        val l = liste(ctx)
        val o = l.firstOrNull { it.getInt("no") == no } ?: return
        l.remove(o)
        kaydet(ctx, l)
        val metin = o.getString("metin")
        val zaman = bicim.format(Date(o.getLong("zaman")))
        if (NovaApp.ayarlar.okulModu) {
            val d = JSONArray(prefs(ctx).getString("kacirilan", "[]")).put("$zaman — $metin")
            prefs(ctx).edit().putString("kacirilan", d.toString()).apply()
            NovaApp.kayit.yaz("HATIRLAT #$no okul modunda; sonra gösterilecek")
            return
        }
        val ac = PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val b = Notification.Builder(ctx, NovaApp.KANAL_UYARI)
            .setSmallIcon(R.drawable.ic_on_plan)
            .setContentTitle("⏰ Nova hatırlatıyor")
            .setContentText(metin)
            .setStyle(Notification.BigTextStyle().bigText(metin))
            .setContentIntent(ac)
            .setAutoCancel(true)
            .setCategory(Notification.CATEGORY_REMINDER)
        try {
            ctx.getSystemService(NotificationManager::class.java).notify(6000 + no, b.build())
        } catch (_: SecurityException) {
        }
        NovaApp.kayit.yaz("HATIRLAT #$no gösterildi")
        AsistanServisi.ornek?.hatirlatmaGeldi(metin)
    }

    class Alici : BroadcastReceiver() {
        override fun onReceive(ctx: Context, intent: Intent) {
            calindi(ctx, intent.getIntExtra("no", -1))
        }
    }

    /** Tablet yeniden başlayınca hatırlatmaları yeniden kurar. Nova'yı başlatmaz. */
    class AcilisAlici : BroadcastReceiver() {
        override fun onReceive(ctx: Context, intent: Intent) {
            if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
                hepsiniYenidenKur(ctx)
            }
        }
    }

    /** "2026-12-08 08:00" ya da "08:00" (bugün/yarın) biçimini çözer. */
    fun zamanCoz(metin: String, dakikaSonra: Int): Long? {
        if (dakikaSonra > 0) return System.currentTimeMillis() + dakikaSonra * 60_000L
        val m = metin.trim()
        listOf("yyyy-MM-dd HH:mm", "yyyy-MM-dd'T'HH:mm", "dd.MM.yyyy HH:mm").forEach { b ->
            try {
                return SimpleDateFormat(b, NovaApp.TR).apply { isLenient = false }.parse(m)?.time
            } catch (_: Exception) {
            }
        }
        val saat = Regex("^(\\d{1,2})[:.](\\d{2})$").find(m) ?: return null
        val c = java.util.Calendar.getInstance()
        c.set(java.util.Calendar.HOUR_OF_DAY, saat.groupValues[1].toInt().coerceIn(0, 23))
        c.set(java.util.Calendar.MINUTE, saat.groupValues[2].toInt().coerceIn(0, 59))
        c.set(java.util.Calendar.SECOND, 0)
        if (c.timeInMillis < System.currentTimeMillis()) c.add(java.util.Calendar.DAY_OF_MONTH, 1)
        return c.timeInMillis
    }
}
