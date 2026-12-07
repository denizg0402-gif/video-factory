package com.nova.asistan

import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/**
 * Uçtan uca: Nova'nın beyni (Ajan) gerçek Claude yerine cihazdaki sahte bir sunucuyla konuşur.
 * Sahte sunucu önce hafıza aracını kullanmasını, sonra cevap vermesini ister. Böylece istek
 * biçimi, araç döngüsü, hafızaya yazma ve cevabın kullanıcıya ulaşması birlikte denenir.
 */
class UcdanUcaTest {
    private val ctx = InstrumentationRegistry.getInstrumentation().targetContext
    private lateinit var sunucu: ServerSocket
    private val istekler = Collections.synchronizedList(mutableListOf<JSONObject>())
    private var eskiAnahtar = ""

    private fun yanit(icerik: JSONArray, durma: String) = JSONObject()
        .put("id", "msg_test").put("type", "message").put("role", "assistant")
        .put("content", icerik).put("stop_reason", durma)

    @Before fun hazirla() {
        sunucu = ServerSocket(0, 10, InetAddress.getByName("127.0.0.1"))
        thread(isDaemon = true) {
            while (!sunucu.isClosed) {
                val s = try {
                    sunucu.accept()
                } catch (_: Exception) {
                    break
                }
                s.use { soket ->
                    val giris = soket.getInputStream()
                    val baslik = java.io.ByteArrayOutputStream()
                    while (true) {
                        val c = giris.read()
                        if (c < 0) break
                        baslik.write(c)
                        val bb = baslik.toByteArray()
                        if (bb.size >= 4 && bb[bb.size - 4] == '\r'.code.toByte() && bb[bb.size - 3] == '\n'.code.toByte() &&
                            bb[bb.size - 2] == '\r'.code.toByte() && bb[bb.size - 1] == '\n'.code.toByte()) break
                    }
                    val uzunluk = String(baslik.toByteArray(), Charsets.ISO_8859_1).split("\r\n")
                        .firstOrNull { it.lowercase().startsWith("content-length:") }
                        ?.substringAfter(':')?.trim()?.toInt() ?: 0
                    val govde = ByteArray(uzunluk)
                    var okunan = 0
                    while (okunan < uzunluk) {
                        val n = giris.read(govde, okunan, uzunluk - okunan)
                        if (n < 0) break
                        okunan += n
                    }
                    val istek = JSONObject(String(govde, 0, okunan, Charsets.UTF_8))
                    istekler.add(istek)
                    val cevap = if (istekler.size == 1) yanit(
                        JSONArray().put(JSONObject().put("type", "text").put("text", "Bunu hatırlıyorum."))
                            .put(
                                JSONObject().put("type", "tool_use").put("id", "toolu_1").put("name", "memory")
                                    .put("input", JSONObject().put("command", "create").put("path", "/memories/test_e2e.md").put("file_text", "Kullanıcı mavi rengi sever."))
                            ),
                        "tool_use"
                    ) else yanit(JSONArray().put(JSONObject().put("type", "text").put("text", "**Tamam**, kaydettim!")), "end_turn")
                    val bayt = cevap.toString().toByteArray(Charsets.UTF_8)
                    val cikis = soket.getOutputStream()
                    cikis.write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${bayt.size}\r\nConnection: close\r\n\r\n".toByteArray())
                    cikis.write(bayt)
                    cikis.flush()
                }
            }
        }
        ctx.getSharedPreferences("nova_test", 0).edit()
            .putString("claude_adresi", "http://127.0.0.1:${sunucu.localPort}/v1/messages").commit()
        eskiAnahtar = NovaApp.ayarlar.apiAnahtari
        NovaApp.ayarlar.apiAnahtari = "test-anahtari"
        NovaApp.ayarlar.okulModu = false
        NovaApp.hafiza.kullaniciSil("/memories/test_e2e.md")
    }

    @After fun temizle() {
        sunucu.close()
        ctx.getSharedPreferences("nova_test", 0).edit().clear().commit()
        NovaApp.ayarlar.apiAnahtari = eskiAnahtar
        try {
            NovaApp.hafiza.kullaniciSil("/memories/test_e2e.md")
        } catch (_: Exception) {
        }
    }

    @Test fun ajanAracKullanirVeCevapVerir() {
        val metinler = Collections.synchronizedList(mutableListOf<String>())
        val hatalar = Collections.synchronizedList(mutableListOf<String>())
        val bitti = CountDownLatch(1)
        val ajan = Ajan(ctx, object : Ajan.Dinleyici {
            override fun asistanMetni(metin: String) { metinler.add(metin) }
            override fun aracKullaniliyor(aciklama: String) {}
            override fun turBitti(okulModuIstendi: Boolean) { bitti.countDown() }
            override fun hata(mesaj: String) { hatalar.add(mesaj) }
        })
        ajan.gonder("Mavi rengi sevdiğimi hatırla", false)
        assertTrue("Ajan zamanında bitmedi", bitti.await(60, TimeUnit.SECONDS))
        ajan.kapat()

        assertTrue("Hata oluştu: $hatalar", hatalar.isEmpty())
        assertEquals(listOf("Bunu hatırlıyorum.", "**Tamam**, kaydettim!"), metinler.toList())
        assertEquals(2, istekler.size)

        // İlk istek: model, sistem istemi, araçlar ve kullanıcı mesajı doğru biçimde.
        val ilk = istekler[0]
        assertEquals(Claude.MODEL, ilk.getString("model"))
        assertTrue(ilk.getString("system").contains("GÜVENLİK"))
        val araclar = ilk.getJSONArray("tools").toString()
        for (a in listOf("memory_20250818", "web_search_20260318", "web_fetch_20260318", "dosya_sil", "hatirlatici_kur", "ekrani_oku")) {
            assertTrue("$a aracı yok", araclar.contains(a))
        }
        assertTrue(ilk.getJSONArray("messages").getJSONObject(0).getString("content").endsWith("Mavi rengi sevdiğimi hatırla"))

        // İkinci istek: asistanın cevabı aynen geri gönderildi, araç sonucu eklendi.
        val mesajlar = istekler[1].getJSONArray("messages")
        assertEquals(3, mesajlar.length())
        assertEquals("assistant", mesajlar.getJSONObject(1).getString("role"))
        val sonuc = mesajlar.getJSONObject(2).getJSONArray("content").getJSONObject(0)
        assertEquals("tool_result", sonuc.getString("type"))
        assertEquals("toolu_1", sonuc.getString("tool_use_id"))
        assertFalse(sonuc.getBoolean("is_error"))
        assertTrue(sonuc.getString("content").startsWith("File created successfully"))

        // Hafızaya gerçekten yazıldı.
        assertEquals("Kullanıcı mavi rengi sever.", NovaApp.hafiza.oku("/memories/test_e2e.md"))
    }

    @Test fun gizliBilgiSifrelenir() {
        val sifreli = Gizli.sifrele("sk-ant-gizli")
        assertTrue(Gizli.sifreliMi(sifreli))
        assertFalse(sifreli.contains("gizli"))
        assertEquals("sk-ant-gizli", Gizli.coz(sifreli))
    }

    @Test fun markdownHataVermez() {
        assertEquals("Kalın ve italik", Bicim.markdown("**Kalın** ve *italik*").toString())
        assertEquals("Başlık\nmadde", Bicim.markdown("# Başlık\n- madde").toString())
        Bicim.markdown("** yarım * işaret ` kod")
    }

    @Test fun hassasBilgiHafizayaYazilmaz() {
        val s = NovaApp.hafiza.calistir(
            JSONObject().put("command", "create").put("path", "/memories/test_e2e.md")
                .put("file_text", "Kartım 4111 1111 1111 1111")
        )
        assertTrue(s.hata)
    }
}
