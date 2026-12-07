package com.nova.asistan

import android.graphics.Typeface
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.BulletSpan
import android.text.style.RelativeSizeSpan
import android.text.style.StyleSpan
import android.text.style.TypefaceSpan

/**
 * Nova'nın cevaplarındaki basit markdown'ı (kalın, italik, başlık, madde, kod) ekranda
 * düzgün gösterir. Bilinmeyen bir şey olursa metni olduğu gibi bırakır; asla hata fırlatmaz.
 */
object Bicim {
    private val KALIN = Regex("\\*\\*(.+?)\\*\\*")
    private val ITALIK = Regex("(?<![*\\w])\\*(?!\\s)(.+?)(?<!\\s)\\*(?![*\\w])")
    private val KOD = Regex("`([^`\\n]+)`")
    private val BASLIK = Regex("^#{1,6}\\s+")
    private val MADDE = Regex("^\\s*[-*•]\\s+")

    fun markdown(metin: String): CharSequence = try {
        cevir(metin)
    } catch (_: Throwable) {
        metin
    }

    private fun cevir(metin: String): CharSequence {
        val sb = SpannableStringBuilder()
        var kodBlogu = false
        val satirlar = metin.split('\n')
        satirlar.forEachIndexed { i, hamSatir ->
            if (hamSatir.trimStart().startsWith("```")) {
                kodBlogu = !kodBlogu
                return@forEachIndexed
            }
            val bas = sb.length
            if (kodBlogu) {
                sb.append(hamSatir)
                sb.setSpan(TypefaceSpan("monospace"), bas, sb.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            } else {
                var satir = hamSatir
                var baslik = false
                var madde = false
                if (BASLIK.containsMatchIn(satir)) {
                    satir = satir.replaceFirst(BASLIK, ""); baslik = true
                } else if (MADDE.containsMatchIn(satir)) {
                    satir = satir.replaceFirst(MADDE, ""); madde = true
                }
                satirIci(sb, satir)
                if (baslik) {
                    sb.setSpan(StyleSpan(Typeface.BOLD), bas, sb.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    sb.setSpan(RelativeSizeSpan(1.12f), bas, sb.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                }
                if (madde && sb.length > bas) sb.setSpan(BulletSpan(18), bas, sb.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
            if (i < satirlar.size - 1) sb.append('\n')
        }
        // Sondaki boş satırları temizle.
        while (sb.isNotEmpty() && sb[sb.length - 1] == '\n') sb.delete(sb.length - 1, sb.length)
        return sb
    }

    /** Bir satır içindeki **kalın**, *italik* ve `kod` işaretlerini uygular. */
    private fun satirIci(sb: SpannableStringBuilder, satir: String) {
        data class Parca(val bas: Int, val son: Int, val ic: String, val tur: Int)
        val parcalar = mutableListOf<Parca>()
        fun topla(r: Regex, tur: Int) = r.findAll(satir).forEach { m ->
            if (parcalar.none { m.range.first < it.son && it.bas < m.range.last + 1 }) {
                parcalar.add(Parca(m.range.first, m.range.last + 1, m.groupValues[1], tur))
            }
        }
        topla(KOD, 2)
        topla(KALIN, 0)
        topla(ITALIK, 1)
        parcalar.sortBy { it.bas }
        var konum = 0
        for (p in parcalar) {
            sb.append(satir, konum, p.bas)
            val b = sb.length
            sb.append(p.ic)
            val span: Any = when (p.tur) {
                0 -> StyleSpan(Typeface.BOLD)
                1 -> StyleSpan(Typeface.ITALIC)
                else -> TypefaceSpan("monospace")
            }
            sb.setSpan(span, b, sb.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            konum = p.son
        }
        sb.append(satir, konum, satir.length)
    }
}
