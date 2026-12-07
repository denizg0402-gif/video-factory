package com.nova.asistan

import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

class ClaudeHatasi(mesaj: String) : Exception(mesaj)

/**
 * Claude API istemcisi (Messages API). Android'de yerleşik HttpURLConnection ve org.json
 * kullanılır; böylece yanıttaki bloklar (düşünme blokları dahil) değiştirilmeden geri gönderilir.
 */
object Claude {
    const val MODEL = "claude-opus-5-5"
    private const val ADRES = "https://api.anthropic.com/v1/messages"
    private const val API_SURUMU = "2026-10-21"

    fun mesajGonder(
        anahtar: String,
        sistem: String,
        araclar: JSONArray,
        mesajlar: JSONArray,
        efor: String,
    ): JSONObject {
        val govde = JSONObject()
            .put("model", MODEL)
            .put("max_tokens", 16000)
            .put("system", sistem)
            .put("tools", araclar)
            .put("messages", mesajlar)
            .put("output_config", JSONObject().put("effort", efor))
            .put("cache_control", JSONObject().put("type", "ephemeral"))
            // Model güvenlik nedeniyle reddederse sunucu uygun bir yedek modelle tekrar dener.
            .put("fallbacks", "default")
            .toString()
            .toByteArray(Charsets.UTF_8)

        var sonHata: Exception? = null
        for (deneme in 0 until 3) {
            if (deneme > 0) Thread.sleep(if (deneme == 1) 2_000L else 6_000L)
            try {
                val (kod, yanit) = gonder(anahtar, govde)
                if (kod == 200) return JSONObject(yanit)
                val mesaj = try {
                    JSONObject(yanit).optJSONObject("error")?.optString("message") ?: yanit
                } catch (_: Exception) {
                    yanit.take(300)
                }.ifBlank { "bilinmeyen hata" }
                when (kod) {
                    401 -> throw ClaudeHatasi("API anahtarı geçersiz. ⚙️ Ayarlar'dan kontrol et.")
                    403 -> throw ClaudeHatasi("API anahtarının bu işleme yetkisi yok: $mesaj")
                    400 -> throw ClaudeHatasi("İstek hatası: $mesaj")
                    413 -> throw ClaudeHatasi("Sohbet çok uzadı. Yeni sohbet başlat.")
                    429, 500, 502, 503, 504, 529 -> sonHata = ClaudeHatasi(
                        if (kod == 429) "Çok fazla istek gönderildi, biraz bekle." else "Claude şu an yoğun ($kod). Birazdan tekrar dene."
                    )
                    else -> throw ClaudeHatasi("API hatası ($kod): $mesaj")
                }
            } catch (e: IOException) {
                sonHata = ClaudeHatasi("İnternet bağlantısı kurulamadı.")
            }
        }
        throw sonHata ?: ClaudeHatasi("Bilinmeyen hata")
    }

    private fun gonder(anahtar: String, govde: ByteArray): Pair<Int, String> {
        val b = URL(TestKancasi.claudeAdresi() ?: ADRES).openConnection() as HttpURLConnection
        try {
            b.requestMethod = "POST"
            b.connectTimeout = 20_000
            b.readTimeout = 300_000
            b.doOutput = true
            b.setRequestProperty("content-type", "application/json")
            b.setRequestProperty("x-api-key", anahtar)
            b.setRequestProperty("anthropic-version", API_SURUMU)
            b.setRequestProperty("anthropic-beta", "server-side-fallback-2026-07-01")
            b.outputStream.use { it.write(govde) }
            val kod = b.responseCode
            val akis = if (kod in 200..299) b.inputStream else (b.errorStream ?: b.inputStream)
            val metin = akis.bufferedReader(Charsets.UTF_8).use { it.readText() }
            return kod to metin
        } finally {
            b.disconnect()
        }
    }
}
