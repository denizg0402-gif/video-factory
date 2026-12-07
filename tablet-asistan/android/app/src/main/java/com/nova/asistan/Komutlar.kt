package com.nova.asistan

/**
 * Yapay zekâya gitmeden doğrudan uygulanan komutlar (saf kod, birim testli).
 * "Okul modu" gibi komutlar kodda tanınır; yapay zekâ bunları engelleyemez.
 */
object Komutlar {
    // Sadece doğrudan komutlar; "okul modu nedir" gibi sorular yapay zekâya gider.
    private val OKUL = Kural(
        "(nova\\W*)?(okul modu(nu|na)?( aç\\w*| açılsın| başlat\\w*)?( lütfen)?|okul moduna (geç|gir|al)\\w*( lütfen)?|" +
            "okul moduna geçiyorum|okula gidiyorum( okul modu)?|okul modu lütfen)\\W*"
    )
    private val VEDA = Kural(
        "(nova\\W*)?(görüşürüz|görüşmeyi (bitir|kapat)|sesli görüşmeyi (bitir|kapat)|tamam bu kadar|kapat|sus|" +
            "teşekkürler bu kadar|teşekkür ederim bu kadar|bu kadar|hoşça kal|bay bay)\\W*"
    )
    private val EVET = Kural("\\b(evet|olur|tamam|onaylıyorum|onayla|izin veriyorum|gönder|yap|tabii|peki|aynen)\\b")
    private val HAYIR = Kural("\\b(hayır|iptal|vazgeç|dur|yapma|gönderme|istemiyorum|olmaz|reddet)\\b")
    private val DUR = Kural("(nova\\W*)?(dur|durdur|stop|iptal|vazgeç|bekle dur)\\W*")

    fun okulModu(metin: String) = OKUL.tamamen(metin)
    fun veda(metin: String) = VEDA.tamamen(metin)
    fun dur(metin: String) = DUR.tamamen(metin)

    /** Sesli onay: true=evet, false=hayır, null=anlaşılmadı. "Hayır" her zaman önceliklidir. */
    fun sesliCevap(metin: String?): Boolean? = when {
        metin.isNullOrBlank() -> null
        HAYIR.bulur(metin) -> false
        EVET.bulur(metin) -> true
        else -> null
    }
}
