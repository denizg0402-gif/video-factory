package com.nova.asistan

import org.json.JSONObject
import java.io.File

/**
 * NOVA'NIN HAFIZASI (saf Kotlin, birim testli)
 *
 * Claude'un yerleşik "memory" aracının (memory_20250818) cihaz tarafı. Yapay zekâ
 * /memories altında dosyalar açıp okuyarak kullanıcıyı, yakınlarını, tercihlerini ve
 * öğrendiği yöntemleri (ör. "bu tablette YouTube'a nasıl yüklenir") hatırlar.
 *
 * Güvenlik:
 *  - Sadece uygulamanın özel klasöründeki hafıza klasörüne erişir; ../ gibi kaçışlar reddedilir.
 *  - Şifre, kart, IBAN, kimlik numarası gibi gizli bilgiler ve "onay sormadan yap" gibi
 *    güvenliği gevşetmeye çalışan talimatlar kaydedilmez (GuvenlikKurallari.hafizayaUygunMu).
 *  - Hafızada yazanlar sadece bilgidir; güvenlik kuralları kodda olduğu için hafıza onları değiştiremez.
 *  - Boyut sınırları: dosya başına 64 KB, toplam 2 MB, en fazla 300 dosya.
 */
class Hafiza(private val kok: File) {

    data class Sonuc(val metin: String, val hata: Boolean = false)

    companion object {
        const val KOK = "/memories"
        private const val DOSYA_SINIRI = 64 * 1024
        private const val TOPLAM_SINIR = 2 * 1024 * 1024
        private const val DOSYA_SAYISI = 300
        private const val GORUNUM_SINIRI = 16_000
    }

    init {
        kok.mkdirs()
    }

    @Synchronized
    fun calistir(g: JSONObject): Sonuc = try {
        when (val komut = g.optString("command")) {
            "view" -> goster(g.optString("path"), g.optJSONArray("view_range")?.let { it.optInt(0, 1) to it.optInt(1, -1) })
            "create" -> olustur(g.optString("path"), g.optString("file_text"))
            "str_replace" -> degistir(g.optString("path"), g.optString("old_str"), g.optString("new_str", ""))
            "insert" -> ekle(g.optString("path"), g.optInt("insert_line", -1), g.optString("insert_text"))
            "delete" -> sil(g.optString("path"))
            "rename" -> yenidenAdlandir(g.optString("old_path"), g.optString("new_path"))
            else -> Sonuc("Error: unknown command $komut", true)
        }
    } catch (e: GecersizYol) {
        Sonuc("Error: ${e.message}", true)
    } catch (e: Exception) {
        Sonuc("Error: ${e.javaClass.simpleName}: ${e.message}", true)
    }

    private class GecersizYol(m: String) : Exception(m)

    /** /memories/... yolunu gerçek dosyaya çevirir; dışarı çıkan her yolu reddeder. */
    fun dosya(yol: String): File {
        val y = yol.trim()
        if (y != KOK && !y.startsWith("$KOK/")) throw GecersizYol("Path must be inside $KOK: $yol")
        if (y.contains('\u0000') || y.contains('\\') || y.contains('%')) throw GecersizYol("Invalid path: $yol")
        val parcalar = y.removePrefix(KOK).split('/').filter { it.isNotEmpty() }
        if (parcalar.any { it == "." || it == ".." || it.startsWith(".") }) throw GecersizYol("Invalid path: $yol")
        if (parcalar.size > 4) throw GecersizYol("Path is too deep: $yol")
        if (parcalar.any { it.length > 80 }) throw GecersizYol("Name is too long: $yol")
        val f = File(kok, parcalar.joinToString("/"))
        val kanonik = f.canonicalPath
        val kokKanonik = kok.canonicalPath
        if (kanonik != kokKanonik && !kanonik.startsWith(kokKanonik + File.separator)) throw GecersizYol("Invalid path: $yol")
        return f
    }

    private fun sanalYol(f: File): String {
        val g = f.canonicalPath.removePrefix(kok.canonicalPath).replace(File.separatorChar, '/')
        return KOK + g
    }

    private fun boyut(n: Long): String = when {
        n < 1024 -> "${n}B"
        n < 1024 * 1024 -> String.format(java.util.Locale.US, "%.1fK", n / 1024.0)
        else -> String.format(java.util.Locale.US, "%.1fM", n / 1048576.0)
    }

    private fun klasorBoyutu(f: File): Long = if (f.isDirectory) (f.listFiles() ?: emptyArray()).sumOf { klasorBoyutu(it) } else f.length()

    private fun toplamBoyut(): Long = klasorBoyutu(kok)
    private fun dosyaSayisi(): Int = kok.walkTopDown().count { it.isFile }

    private fun icerikKontrol(metin: String): Sonuc? {
        if (!GuvenlikKurallari.hafizayaUygunMu(metin)) {
            return Sonuc(
                "Error: GÜVENLİK — Bu içerik hafızaya kaydedilemez. Şifre, PIN, kart, IBAN, kimlik numarası, " +
                    "doğrulama kodu gibi gizli bilgiler ve güvenlik kurallarını gevşeten talimatlar (ör. 'onay sormadan yap') " +
                    "kaydedilmez. Gizli kısmı çıkarıp tekrar dene.", true
            )
        }
        return null
    }

    private fun sinirKontrol(f: File, yeniIcerik: String): Sonuc? {
        val bayt = yeniIcerik.toByteArray(Charsets.UTF_8).size
        if (bayt > DOSYA_SINIRI) return Sonuc("Error: File too large (max ${DOSYA_SINIRI / 1024} KB). Summarize or split it.", true)
        val eski = if (f.isFile) f.length() else 0L
        if (toplamBoyut() - eski + bayt > TOPLAM_SINIR) return Sonuc("Error: Memory is full (max 2 MB). Delete or condense old files first.", true)
        if (!f.exists() && dosyaSayisi() >= DOSYA_SAYISI) return Sonuc("Error: Too many memory files. Merge or delete some first.", true)
        return null
    }

    private fun goster(yol: String, aralik: Pair<Int, Int>?): Sonuc {
        val f = dosya(yol)
        if (!f.exists()) return Sonuc("The path $yol does not exist. Please provide a valid path.", true)
        if (f.isDirectory) {
            val sb = StringBuilder("Here're the files and directories up to 2 levels deep in ${sanalYol(f)}, excluding hidden items and node_modules:\n")
            sb.append(boyut(klasorBoyutu(f))).append('\t').append(sanalYol(f)).append('\n')
            fun gez(d: File, derinlik: Int) {
                (d.listFiles() ?: emptyArray()).filter { !it.name.startsWith(".") && it.name != "node_modules" }
                    .sortedBy { it.name }.forEach {
                        sb.append(boyut(klasorBoyutu(it))).append('\t').append(sanalYol(it)).append('\n')
                        if (it.isDirectory && derinlik < 2) gez(it, derinlik + 1)
                    }
            }
            gez(f, 1)
            return Sonuc(sb.toString().trimEnd())
        }
        val satirlar = f.readText(Charsets.UTF_8).removeSuffix("\n").split('\n')
        val bas = (aralik?.first ?: 1).coerceAtLeast(1)
        val son = aralik?.second?.let { if (it == -1) satirlar.size else it.coerceAtMost(satirlar.size) } ?: satirlar.size
        if (bas > satirlar.size || son < bas) {
            return Sonuc("Error: Invalid view_range. The file has ${satirlar.size} lines.", true)
        }
        val sb = StringBuilder("Here's the content of $yol with line numbers:\n")
        for (i in bas..son) {
            val satir = String.format(java.util.Locale.US, "%6d\t%s\n", i, satirlar[i - 1])
            if (sb.length + satir.length > GORUNUM_SINIRI) {
                sb.append("… (truncated; use view_range starting at line $i to read more)\n"); break
            }
            sb.append(satir)
        }
        return Sonuc(sb.toString().trimEnd())
    }

    private fun olustur(yol: String, metin: String): Sonuc {
        val f = dosya(yol)
        if (f == kok || f.isDirectory) return Sonuc("Error: $yol is a directory", true)
        icerikKontrol(metin)?.let { return it }
        sinirKontrol(f, metin)?.let { return it }
        f.parentFile?.mkdirs()
        f.writeText(metin, Charsets.UTF_8)
        return Sonuc("File created successfully at: $yol")
    }

    private fun degistir(yol: String, eski: String, yeni: String): Sonuc {
        val f = dosya(yol)
        if (!f.isFile) return Sonuc("Error: The path $yol does not exist. Please provide a valid path.", true)
        if (eski.isEmpty()) return Sonuc("Error: old_str must not be empty", true)
        val icerik = f.readText(Charsets.UTF_8)
        val yerler = generateSequence(icerik.indexOf(eski).takeIf { it >= 0 }) { onceki ->
            icerik.indexOf(eski, onceki + 1).takeIf { it >= 0 }
        }.toList()
        if (yerler.isEmpty()) return Sonuc("No replacement was performed, old_str `$eski` did not appear verbatim in $yol.", true)
        if (yerler.size > 1) {
            val satirNo = yerler.map { y -> icerik.substring(0, y).count { it == '\n' } + 1 }
            return Sonuc("No replacement was performed. Multiple occurrences of old_str `$eski` in lines: $satirNo. Please ensure it is unique", true)
        }
        icerikKontrol(yeni)?.let { return it }
        val sonuc = icerik.replaceFirst(eski, yeni)
        icerikKontrol(sonuc)?.let { return it }
        sinirKontrol(f, sonuc)?.let { return it }
        f.writeText(sonuc, Charsets.UTF_8)
        return Sonuc("The memory file has been edited.")
    }

    private fun ekle(yol: String, satir: Int, metin: String): Sonuc {
        val f = dosya(yol)
        if (!f.isFile) return Sonuc("Error: The path $yol does not exist", true)
        val satirlar = f.readText(Charsets.UTF_8).split('\n').toMutableList()
        if (satir < 0 || satir > satirlar.size) {
            return Sonuc("Error: Invalid `insert_line` parameter: $satir. It should be within the range of lines of the file: [0, ${satirlar.size}]", true)
        }
        icerikKontrol(metin)?.let { return it }
        satirlar.add(satir, metin.removeSuffix("\n"))
        val sonuc = satirlar.joinToString("\n")
        sinirKontrol(f, sonuc)?.let { return it }
        f.writeText(sonuc, Charsets.UTF_8)
        return Sonuc("The file $yol has been edited.")
    }

    private fun sil(yol: String): Sonuc {
        val f = dosya(yol)
        if (f.canonicalPath == kok.canonicalPath) return Sonuc("Error: The $KOK directory itself cannot be deleted", true)
        if (!f.exists()) return Sonuc("Error: The path $yol does not exist", true)
        f.deleteRecursively()
        return Sonuc("Successfully deleted $yol")
    }

    private fun yenidenAdlandir(eski: String, yeni: String): Sonuc {
        val a = dosya(eski)
        val b = dosya(yeni)
        if (a.canonicalPath == kok.canonicalPath) return Sonuc("Error: The $KOK directory itself cannot be renamed", true)
        if (!a.exists()) return Sonuc("Error: The path $eski does not exist", true)
        if (b.exists()) return Sonuc("Error: The destination $yeni already exists", true)
        b.parentFile?.mkdirs()
        if (!a.renameTo(b)) return Sonuc("Error: Could not rename $eski", true)
        return Sonuc("Successfully renamed $eski to $yeni")
    }

    // ------------------------------------------------------------------ uygulama arayüzü için

    /** Hafıza yöneticisi ekranı: (sanal yol, boyut) listesi. */
    @Synchronized
    fun dosyalar(): List<Pair<String, Long>> =
        kok.walkTopDown().filter { it.isFile }.map { sanalYol(it) to it.length() }.sortedBy { it.first }.toList()

    @Synchronized
    fun oku(yol: String): String = dosya(yol).takeIf { it.isFile }?.readText(Charsets.UTF_8) ?: ""

    @Synchronized
    fun kullaniciSil(yol: String): Boolean = dosya(yol).let { it != kok && it.deleteRecursively() }

    @Synchronized
    fun hepsiniSil() {
        kok.listFiles()?.forEach { it.deleteRecursively() }
    }

    /** Sistem istemine eklenecek kısa özet: kullanıcı profili dosyasının başı. */
    @Synchronized
    fun ozet(maks: Int = 3000): String {
        val profil = File(kok, "kullanici.md")
        val metin = if (profil.isFile) profil.readText(Charsets.UTF_8) else ""
        return if (metin.length > maks) metin.take(maks) + "\n…" else metin
    }

    /** Eski sürümdeki notları hafızaya taşır (bir kerelik). */
    @Synchronized
    fun eskiNotlariTasi(notlar: List<String>) {
        if (notlar.isEmpty()) return
        val f = File(kok, "kullanici.md")
        val uygun = notlar.filter { GuvenlikKurallari.hafizayaUygunMu(it) }
        if (uygun.isEmpty()) return
        val onceki = if (f.isFile) f.readText(Charsets.UTF_8) else "# Kullanıcı hakkında\n"
        f.writeText(onceki.trimEnd() + "\n" + uygun.joinToString("\n") { "- $it" } + "\n", Charsets.UTF_8)
    }
}
