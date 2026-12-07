package com.nova.asistan

import org.json.JSONArray
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

class DepolamaTest {
    private lateinit var kok: File
    private lateinit var d: Depolama
    private val sorulanlar = mutableListOf<Karar>()
    private var cevap = true

    @Before fun kur() {
        kok = File(System.getProperty("java.io.tmpdir"), "nova-depo-" + System.nanoTime()).apply { mkdirs() }
        File(kok, "Download").mkdirs()
        File(kok, "Download/rapor.txt").writeText("Merhaba dünya\nKart: 4111 1111 1111 1111\n")
        File(kok, "Download/buyuk.mp4").writeBytes(ByteArray(3_000_000))
        File(kok, "Movies").mkdirs()
        File(kok, "Movies/buyuk.mp4").writeBytes(ByteArray(3_000_000))
        File(kok, "Android/data/com.whatsapp").mkdirs()
        File(kok, "Android/data/com.whatsapp/gizli.db").writeText("x")
        File(kok, "Documents").mkdirs()
        File(kok, "Documents/sifrelerim.txt").writeText("gizli")
        d = Depolama(listOf(kok), { k, _ ->
            when (k) {
                is Karar.Izin -> null
                is Karar.Engel -> "GÜVENLİK KATMANI ENGELLEDİ: ${k.neden}"
                is Karar.Onay -> {
                    sorulanlar += k; if (cevap) null else "REDDEDİLDİ"
                }
            }
        })
    }

    @After fun temizle() {
        kok.deleteRecursively()
    }

    @Test fun analiz() {
        val a = d.analiz()
        assertTrue(a, a.contains("video"))
        assertTrue(a, a.contains("Muhtemel kopya"))
        assertFalse("Android/data taranmamalı", a.contains("gizli.db"))
    }

    @Test fun listeleVeAra() {
        assertTrue(d.listele("Download").contains("rapor.txt"))
        assertTrue(d.listele("indirilenler").contains("rapor.txt"))
        assertTrue(d.ara("RAPOR").contains("rapor.txt"))
        assertTrue(d.ara("", tur = "video").contains("buyuk.mp4"))
        assertTrue(d.listele("Android/data").startsWith("GÜVENLİK"))
        assertTrue(d.listele("/system").startsWith("GÜVENLİK"))
        assertTrue(d.listele("../../etc").startsWith("GÜVENLİK"))
    }

    @Test fun okumaGizler() {
        val s = d.oku("Download/rapor.txt") as String
        assertTrue(s.contains("Merhaba dünya"))
        assertFalse(s.contains("4111"))
        assertTrue(sorulanlar.isEmpty())
        d.oku("Documents/sifrelerim.txt")
        assertTrue((sorulanlar.last() as Karar.Onay).sadeceDokunma)
        assertTrue((d.oku("Android/data/com.whatsapp/gizli.db") as String).startsWith("GÜVENLİK"))
    }

    @Test fun silVeGeriAl() {
        val s = d.sil(listOf("Download/buyuk.mp4", "Download/rapor.txt"))
        assertTrue(s, s.contains("2 öğe çöp kutusuna"))
        assertEquals(1, sorulanlar.size) // tek onay
        assertFalse(File(kok, "Download/buyuk.mp4").exists())
        assertTrue(d.cop("listele").contains("buyuk.mp4"))
        assertTrue(d.cop("geri_al").contains("2 öğe geri alındı"))
        assertTrue(File(kok, "Download/buyuk.mp4").exists())
    }

    @Test fun reddedilenSilmeYapilmaz() {
        cevap = false
        assertTrue(d.sil(listOf("Download/rapor.txt")).startsWith("REDDEDİLDİ"))
        assertTrue(File(kok, "Download/rapor.txt").exists())
    }

    @Test fun anaKlasorlerSilinemez() {
        assertTrue(d.sil(listOf("Download")).startsWith("GÜVENLİK"))
        assertTrue(d.sil(listOf("/")).startsWith("GÜVENLİK"))
        assertTrue(d.sil(listOf("Android/data/com.whatsapp")).startsWith("GÜVENLİK"))
        assertTrue(File(kok, "Download").exists())
    }

    @Test fun copKutusuDogrudanErisilemez() {
        d.sil(listOf("Download/rapor.txt"))
        assertTrue(d.listele(".NovaCopKutusu").startsWith("GÜVENLİK"))
        assertTrue(d.sil(listOf(".NovaCopKutusu")).startsWith("GÜVENLİK"))
    }

    @Test fun copBosaltOnayIster() {
        d.sil(listOf("Download/rapor.txt"))
        sorulanlar.clear()
        assertTrue(d.cop("bosalt").contains("kalıcı olarak silindi"))
        assertEquals(1, sorulanlar.size)
        assertEquals("Çöp kutusu boş.", d.cop("listele"))
    }

    @Test fun otomatikTemizlik() {
        var simdi = System.currentTimeMillis()
        val d2 = Depolama(listOf(kok), { _, _ -> null }, saat = { simdi })
        d2.sil(listOf("Download/rapor.txt"))
        simdi += 31L * 24 * 3600 * 1000
        d2.otomatikTemizle()
        assertEquals("Çöp kutusu boş.", d2.cop("listele"))
    }

    @Test fun tasiVeYaz() {
        assertTrue(d.klasorOlustur("Documents/Nova").startsWith("Klasör oluşturuldu"))
        assertTrue(d.tasi("Download/rapor.txt", "Documents/Nova").startsWith("Taşındı"))
        assertTrue(File(kok, "Documents/Nova/rapor.txt").exists())
        assertTrue(d.yaz("Documents/Nova/not.txt", "alışveriş: süt").startsWith("Kaydedildi"))
        assertTrue(d.yaz("Android/data/x.txt", "x").startsWith("GÜVENLİK"))
    }

    @Test fun resimVePdfBloklari() {
        File(kok, "Download/a.pdf").writeBytes("%PDF-1.4".toByteArray())
        val pdf = d.oku("Download/a.pdf") as JSONArray
        assertEquals("document", pdf.getJSONObject(0).getString("type"))
        File(kok, "Download/r.png").writeBytes(ByteArray(10))
        val d3 = Depolama(listOf(kok), { _, _ -> null }, resimHazirla = { "image/jpeg" to ByteArray(4) })
        val resim = d3.oku("Download/r.png") as JSONArray
        assertEquals("image", resim.getJSONObject(0).getString("type"))
    }
}
