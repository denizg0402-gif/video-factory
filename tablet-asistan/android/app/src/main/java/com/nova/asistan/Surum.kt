package com.nova.asistan

import org.json.JSONObject

/** GitHub'daki "nova-apk" sürümünün bilgisi (saf kod, birim testli). */
data class Surum(
    val kod: Long,
    val ad: String,
    val sha256: String,
    val notlar: String,
    val apkAdresi: String,
    val apkBoyutu: Long,
) {
    companion object {
        /**
         * GitHub sürüm yanıtı ve nova-surum.json içeriğinden sürüm bilgisini çıkarır.
         * Eksik veya bozuksa null döner (güncelleme yapılmaz).
         */
        fun coz(surumYaniti: String, surumDosyasi: String): Surum? = try {
            val r = JSONObject(surumYaniti)
            val varliklar = r.getJSONArray("assets")
            var apk: JSONObject? = null
            for (i in 0 until varliklar.length()) {
                val v = varliklar.getJSONObject(i)
                if (v.optString("name") == "Nova-Asistan.apk") apk = v
            }
            val j = JSONObject(surumDosyasi)
            val sha = j.optString("sha256").lowercase()
            val kod = j.optLong("versionCode", -1)
            if (apk == null || kod <= 0 || !sha.matches(Regex("[0-9a-f]{64}"))) null
            else Surum(
                kod = kod,
                ad = j.optString("versionName", kod.toString()),
                sha256 = sha,
                notlar = j.optString("notlar").take(500),
                apkAdresi = apk.getString("url"),
                apkBoyutu = apk.optLong("size", 0),
            )
        } catch (_: Exception) {
            null
        }

        /** nova-surum.json dosyasının API adresi (sürüm yanıtındaki varlıklardan). */
        fun bilgiDosyasiAdresi(surumYaniti: String): String? = try {
            val varliklar = JSONObject(surumYaniti).getJSONArray("assets")
            (0 until varliklar.length()).map { varliklar.getJSONObject(it) }
                .firstOrNull { it.optString("name") == "nova-surum.json" }?.getString("url")
        } catch (_: Exception) {
            null
        }

        fun sha256(veri: java.io.File): String {
            val md = java.security.MessageDigest.getInstance("SHA-256")
            veri.inputStream().use { giris ->
                val tampon = ByteArray(64 * 1024)
                while (true) {
                    val r = giris.read(tampon)
                    if (r < 0) break
                    md.update(tampon, 0, r)
                }
            }
            return md.digest().joinToString("") { "%02x".format(it) }
        }
    }

    fun dahaYeniMi(mevcutKod: Long) = kod > mevcutKod
}
