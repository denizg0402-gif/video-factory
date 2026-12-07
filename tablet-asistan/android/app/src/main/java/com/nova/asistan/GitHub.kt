package com.nova.asistan

import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL

class GitHubHatasi(mesaj: String) : Exception(mesaj)

/**
 * GitHub API istemcisi (video fabrikası ve otomatik güncelleme için).
 * Token sadece api.github.com'a gönderilir; dosya indirirken GitHub'ın yönlendirdiği
 * imzalı adrese token GÖNDERİLMEZ.
 */
object GitHub {
    private const val API = "https://api.github.com/"

    private fun baglanti(adres: String, ikili: Boolean, token: String): HttpURLConnection {
        require(adres.startsWith(API)) { "Sadece GitHub API adresleri" }
        val b = URL(adres).openConnection() as HttpURLConnection
        b.instanceFollowRedirects = false
        b.connectTimeout = 20_000
        b.readTimeout = 120_000
        if (token.isNotBlank()) b.setRequestProperty("Authorization", "Bearer $token")
        b.setRequestProperty("Accept", if (ikili) "application/octet-stream" else "application/vnd.github+json")
        b.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
        b.setRequestProperty("User-Agent", "Nova-Asistan")
        return b
    }

    private fun hata(kod: Int, tokenVar: Boolean): GitHubHatasi = GitHubHatasi(
        when (kod) {
            401 -> "GitHub token geçersiz veya süresi dolmuş. Nova ⚙️ Ayarlar'dan yeni token gir."
            403 -> "GitHub erişimi reddedildi (token yetkisi yetersiz veya istek sınırı doldu)."
            404 -> if (tokenVar) "GitHub'da bulunamadı (token bu depoya erişemiyor olabilir)."
            else "GitHub'da bulunamadı. Depo özelse Nova ⚙️ Ayarlar'a GitHub token girmelisin."
            else -> "GitHub hatası ($kod)."
        }
    )

    fun json(adres: String, token: String): String {
        val b = baglanti(adres, false, token)
        try {
            val kod = b.responseCode
            if (kod !in 200..299) throw hata(kod, token.isNotBlank())
            return b.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            b.disconnect()
        }
    }

    fun indir(adres: String, token: String, isle: (InputStream, Long) -> Unit) {
        val b = baglanti(adres, true, token)
        try {
            val kod = b.responseCode
            if (kod in 300..399) {
                val yeni = b.getHeaderField("Location") ?: throw GitHubHatasi("İndirme adresi alınamadı.")
                if (!yeni.startsWith("https://")) throw GitHubHatasi("Güvensiz indirme adresi.")
                b.disconnect()
                val b2 = URL(yeni).openConnection() as HttpURLConnection
                b2.connectTimeout = 20_000
                b2.readTimeout = 120_000
                try {
                    val k2 = b2.responseCode
                    if (k2 !in 200..299) throw GitHubHatasi("İndirme hatası ($k2).")
                    b2.inputStream.use { isle(it, b2.contentLengthLong) }
                } finally {
                    b2.disconnect()
                }
                return
            }
            if (kod !in 200..299) throw hata(kod, token.isNotBlank())
            b.inputStream.use { isle(it, b.contentLengthLong) }
        } finally {
            b.disconnect()
        }
    }

    fun indirMetin(adres: String, token: String, sinir: Int = 1_000_000): String {
        var metin = ""
        indir(adres, token) { akis, _ ->
            val veri = akis.readNBytesUyumlu(sinir)
            metin = String(veri, Charsets.UTF_8)
        }
        return metin
    }

    private fun InputStream.readNBytesUyumlu(n: Int): ByteArray {
        val cikis = java.io.ByteArrayOutputStream()
        val tampon = ByteArray(16 * 1024)
        var kalan = n
        while (kalan > 0) {
            val r = read(tampon, 0, minOf(tampon.size, kalan))
            if (r < 0) break
            cikis.write(tampon, 0, r)
            kalan -= r
        }
        return cikis.toByteArray()
    }
}
