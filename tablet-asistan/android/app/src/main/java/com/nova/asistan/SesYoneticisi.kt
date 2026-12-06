package com.nova.asistan

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener

/** Türkçe konuşma tanıma (mikrofon) ve seslendirme. Tüm metotlar ana iş parçacığında çalışır. */
class SesYoneticisi(private val ctx: Context, private val dinleyici: Dinleyici) {

    interface Dinleyici {
        fun duyuldu(metin: String)
        fun duyulamadi(hataKodu: Int)
        fun konusmaBitti()
        fun sesDurumu(d: Durum)
    }

    private var tts: TextToSpeech? = null
    private var ttsHazir = false
    private var tanima: SpeechRecognizer? = null
    @Volatile
    var konusuyor = false
        private set
    @Volatile
    var dinliyor = false
        private set

    /** Ayarlanırsa bir sonraki tanıma sonucu normal akış yerine buraya gider (evet/hayır gibi). */
    var tekSeferlik: ((String?) -> Unit)? = null

    init {
        tts = TextToSpeech(ctx) { durum ->
            if (durum == TextToSpeech.SUCCESS) {
                tts?.language = NovaApp.TR
                tts?.setSpeechRate(1.05f)
                ttsHazir = true
            }
        }
        tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {}
            override fun onDone(utteranceId: String?) {
                if (utteranceId == "son") NovaApp.ana.post { bitti() }
            }

            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) {
                if (utteranceId == "son") NovaApp.ana.post { bitti() }
            }

            override fun onStop(utteranceId: String?, interrupted: Boolean) {
                NovaApp.ana.post { bitti() }
            }
        })
    }

    private fun bitti() {
        if (!konusuyor) return
        konusuyor = false
        dinleyici.konusmaBitti()
    }

    fun konus(metin: String) {
        val temiz = sadelestir(metin)
        if (!ttsHazir || temiz.isBlank()) {
            NovaApp.ana.post { dinleyici.konusmaBitti() }
            return
        }
        dinlemeyiDurdur()
        konusuyor = true
        dinleyici.sesDurumu(Durum.KONUSUYOR)
        val parcalar = parcala(temiz)
        parcalar.forEachIndexed { i, p ->
            tts?.speak(p, TextToSpeech.QUEUE_ADD, null, if (i == parcalar.lastIndex) "son" else "p$i")
        }
    }

    fun sustur() {
        if (konusuyor) {
            tts?.stop()
            NovaApp.ana.post { bitti() }
        }
    }

    fun dinle() {
        if (!SpeechRecognizer.isRecognitionAvailable(ctx)) {
            dinleyici.duyulamadi(-1); return
        }
        if (tanima == null) {
            tanima = SpeechRecognizer.createSpeechRecognizer(ctx).also { it.setRecognitionListener(tanimaDinleyici) }
        }
        val niyet = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "tr-TR")
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L)
        }
        dinliyor = true
        dinleyici.sesDurumu(Durum.DINLIYOR)
        try {
            tanima?.startListening(niyet)
        } catch (_: Exception) {
            dinliyor = false
            dinleyici.duyulamadi(SpeechRecognizer.ERROR_CLIENT)
        }
    }

    fun dinlemeyiDurdur() {
        if (dinliyor) {
            dinliyor = false
            try {
                tanima?.cancel()
            } catch (_: Exception) {
            }
        }
    }

    fun kapat() {
        tekSeferlik = null
        try {
            tanima?.destroy()
        } catch (_: Exception) {
        }
        tanima = null
        tts?.stop()
        tts?.shutdown()
        tts = null
    }

    private val tanimaDinleyici = object : RecognitionListener {
        override fun onReadyForSpeech(params: Bundle?) {}
        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(rmsdB: Float) {}
        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {}
        override fun onPartialResults(partialResults: Bundle?) {}
        override fun onEvent(eventType: Int, params: Bundle?) {}

        override fun onError(error: Int) {
            if (!dinliyor) return
            dinliyor = false
            val tek = tekSeferlik
            if (tek != null) {
                tekSeferlik = null; tek(null); return
            }
            dinleyici.duyulamadi(error)
        }

        override fun onResults(results: Bundle?) {
            dinliyor = false
            val metin = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.trim()
            val tek = tekSeferlik
            if (tek != null) {
                tekSeferlik = null; tek(metin); return
            }
            if (metin.isNullOrBlank()) dinleyici.duyulamadi(SpeechRecognizer.ERROR_NO_MATCH)
            else dinleyici.duyuldu(metin)
        }
    }

    /** Markdown, bağlantı ve emojileri seslendirmeden önce temizler. */
    private fun sadelestir(s: String): String = s
        .replace(Regex("```[\\s\\S]*?```"), " ")
        .replace(Regex("\\[([^\\]]+)]\\([^)]+\\)"), "$1")
        .replace(Regex("https?://\\S+"), "bağlantı")
        .replace(Regex("[*_#`>|~]"), "")
        .replace(Regex("(?m)^\\s*[-•]\\s+"), "")
        .replace(Regex("[\\p{So}\\p{Cn}]"), "")
        .replace(Regex("\\s+"), " ")
        .trim()

    private fun parcala(s: String): List<String> {
        val maks = 3500
        if (s.length <= maks) return listOf(s)
        val sonuc = ArrayList<String>()
        var kalan = s
        while (kalan.length > maks) {
            var kes = kalan.lastIndexOf(". ", maks)
            if (kes < 500) kes = maks
            sonuc.add(kalan.substring(0, kes + 1))
            kalan = kalan.substring(kes + 1)
        }
        if (kalan.isNotBlank()) sonuc.add(kalan)
        return sonuc
    }
}
