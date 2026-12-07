package com.nova.asistan

import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Nova'daki her sınıfı cihazda yükler ve sabitlerini (regex'ler dahil) oluşturur.
 * İlk sürümdeki açılış çökmesi (Android'in desteklemediği "(?U)" regex bayrağı)
 * tam olarak bu testin yakalayacağı türden bir hataydı.
 */
class SiniflarYukleniyorTest {

    @Suppress("DEPRECATION")
    private fun novaSiniflari(): List<String> {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        return try {
            dalvik.system.DexFile(ctx.packageCodePath).entries().toList()
                .filter { it.startsWith("com.nova.asistan.") && !it.contains("Test") }
        } catch (_: Exception) {
            emptyList()
        }
    }

    @Test fun herSinifYuklenir() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        val yukleyici = ctx.classLoader
        val siniflar = novaSiniflari().ifEmpty {
            listOf("AsistanServisi", "KontrolServisi", "BildirimServisi", "MainActivity", "Ajan", "Claude",
                "Guvenlik", "GuvenlikKurallari", "Gizle", "Komutlar", "SesYoneticisi", "Uygulamalar", "NovaApp")
                .map { "com.nova.asistan.$it" }
        }
        val hatalar = mutableListOf<String>()
        for (ad in siniflar) {
            try {
                Class.forName(ad, true, yukleyici)
            } catch (e: Throwable) {
                val kok = generateSequence(e as Throwable?) { it.cause }.last()
                hatalar += "$ad -> ${kok.javaClass.simpleName}: ${kok.message}"
            }
        }
        assertTrue("Yüklenemeyen sınıflar:\n" + hatalar.joinToString("\n"), hatalar.isEmpty())
        assertTrue("Sınıf bulunamadı", siniflar.size >= 10)
    }
}
