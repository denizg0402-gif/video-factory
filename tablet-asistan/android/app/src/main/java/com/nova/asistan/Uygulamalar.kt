package com.nova.asistan

import android.content.Context
import android.content.Intent
import java.util.concurrent.ConcurrentHashMap

object Uygulamalar {
    private val etiketler = ConcurrentHashMap<String, String>()

    fun etiket(ctx: Context, paket: String?): String {
        if (paket.isNullOrBlank()) return "?"
        return etiketler.getOrPut(paket) {
            try {
                val pm = ctx.packageManager
                pm.getApplicationLabel(pm.getApplicationInfo(paket, 0)).toString()
            } catch (_: Exception) {
                paket
            }
        }
    }

    /** (etiket, paket) listesi: ana ekranda görünen uygulamalar. */
    fun baslatilabilirler(ctx: Context): List<Pair<String, String>> {
        val pm = ctx.packageManager
        val niyet = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(niyet, 0)
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
            .filter { it.second != ctx.packageName }
            .distinctBy { it.second }
            .sortedBy { it.first.lowercase(NovaApp.TR) }
    }

    fun sade(s: String): String = s.lowercase(NovaApp.TR)
        .replace('ı', 'i').replace('ş', 's').replace('ğ', 'g')
        .replace('ü', 'u').replace('ö', 'o').replace('ç', 'c').replace(" ", "")

    /** Ada veya paket adına göre uygulama bulur. Birden çok aday varsa hepsini döner. */
    fun bul(ctx: Context, ad: String): List<Pair<String, String>> {
        val liste = baslatilabilirler(ctx)
        liste.firstOrNull { it.second == ad }?.let { return listOf(it) }
        val a = sade(ad)
        liste.filter { sade(it.first) == a }.takeIf { it.isNotEmpty() }?.let { return it }
        return liste.filter { sade(it.first).contains(a) || (sade(it.first).length >= 4 && a.contains(sade(it.first))) }
    }

    fun ac(ctx: Context, paket: String): Boolean {
        val niyet = ctx.packageManager.getLaunchIntentForPackage(paket) ?: return false
        niyet.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
        ctx.startActivity(niyet)
        return true
    }
}
