package com.nova.asistan

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.Dialog
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView

class MainActivity : Activity(), AsistanServisi.Arayuz {

    companion object {
        @Volatile
        var gorunur: MainActivity? = null
    }

    private lateinit var sohbet: LinearLayout
    private lateinit var kaydirma: ScrollView
    private lateinit var durumYazi: TextView
    private lateinit var girdi: EditText
    private lateinit var gonderDugmesi: TextView
    private lateinit var sesDugmesi: TextView
    private lateinit var izinPaneli: LinearLayout
    private var onayDialog: Dialog? = null
    private var uyuyor = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        sohbet = findViewById(R.id.sohbet)
        kaydirma = findViewById(R.id.kaydirma)
        durumYazi = findViewById(R.id.durum)
        girdi = findViewById(R.id.girdi)
        gonderDugmesi = findViewById(R.id.gonderDugmesi)
        sesDugmesi = findViewById(R.id.sesDugmesi)
        izinPaneli = findViewById(R.id.izinPaneli)

        gonderDugmesi.setOnClickListener { gonderVeyaDurdur() }
        girdi.setOnEditorActionListener { _, id, _ ->
            if (id == EditorInfo.IME_ACTION_SEND) {
                gonderVeyaDurdur(); true
            } else false
        }
        sesDugmesi.setOnClickListener { sesliGorusme() }
        findViewById<View>(R.id.ayarDugmesi).setOnClickListener { ayarlariGoster() }
        findViewById<View>(R.id.okulDugmesi).setOnClickListener { okulModuSor() }

        uyanmaKontrolu(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        uyanmaKontrolu(intent)
    }

    override fun onResume() {
        super.onResume()
        gorunur = this
        AsistanServisi.arayuzler.addIfAbsent(this)
        izinleriGoster()
        if (!uyuyor) {
            AsistanServisi.ornek?.onPlanaGec() // mikrofon izni sonradan verildiyse güncelle
            gecmisiCiz()
        }
    }

    override fun onPause() {
        super.onPause()
        if (gorunur === this) gorunur = null
        AsistanServisi.arayuzler.remove(this)
    }

    // ------------------------------------------------------------------ okul modu / uyanma

    private fun simgedenMi(i: Intent?): Boolean =
        i != null && i.action == Intent.ACTION_MAIN && i.hasCategory(Intent.CATEGORY_LAUNCHER) &&
            (i.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) == 0

    private fun uyanmaKontrolu(i: Intent?) {
        val ayar = NovaApp.ayarlar
        if (ayar.okulModu) {
            if (simgedenMi(i)) {
                ayar.okulModu = false
                NovaApp.kayit.yaz("OKUL MODU kapandı (simgeye dokunuldu)")
                AsistanServisi.gecmisEkle("sistem", "👋 Tekrar hoş geldin! Okul modu kapandı, Nova uyandı.")
            } else {
                uykuEkrani(); return
            }
        }
        uyuyor = false
        girdi.isEnabled = true
        AsistanServisi.baslat(this)
        gecmisiCiz()
    }

    private fun uykuEkrani() {
        uyuyor = true
        sohbet.removeAllViews()
        balonEkle("sistem", "📚 Okul modundayım ve uyuyorum.\nUyandırmak için ana ekrandaki Nova simgesine dokun.")
        girdi.isEnabled = false
        durumYazi.text = "Okul modu"
    }

    private fun okulModuSor() {
        if (uyuyor) return
        AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
            .setTitle("📚 Okul modu")
            .setMessage("Nova tamamen uyuyacak: dinlemez, konuşmaz, ekranına dokunmaz. Uygulama simgesine tekrar dokunana kadar uyanmaz.")
            .setPositiveButton("Okul moduna geç") { _, _ ->
                val s = AsistanServisi.ornek
                if (s != null) s.okulModunaGir() else {
                    NovaApp.ayarlar.okulModu = true; okulModuAcildi()
                }
            }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    override fun okulModuAcildi() {
        runOnUiThread {
            uykuEkrani()
            NovaApp.ana.postDelayed({ finishAndRemoveTask() }, 2500)
        }
    }

    // ------------------------------------------------------------------ sohbet

    private fun servis(islem: (AsistanServisi) -> Unit) {
        val s = AsistanServisi.ornek
        if (s != null) {
            islem(s); return
        }
        AsistanServisi.baslat(this)
        NovaApp.ana.postDelayed({ AsistanServisi.ornek?.let(islem) }, 400)
    }

    private fun gonderVeyaDurdur() {
        if (uyuyor) return
        val s = AsistanServisi.ornek
        if (s != null && s.ajan.calisiyor) {
            s.durdur(); return
        }
        val metin = girdi.text.toString().trim()
        if (metin.isEmpty()) return
        girdi.setText("")
        servis { it.kullaniciMesaji(metin, false) }
    }

    private fun sesliGorusme() {
        if (uyuyor) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1); return
        }
        servis { s -> if (s.sesliGorusme) s.sesliGorusmeBitir() else s.sesliGorusmeBaslat() }
    }

    private fun gecmisiCiz() {
        if (uyuyor) return
        sohbet.removeAllViews()
        if (AsistanServisi.gecmis.isEmpty()) {
            balonEkle(
                "asistan",
                "Merhaba! Ben Nova ✨\nYazabilir ya da 🎤'ye dokunup benimle konuşabilirsin. Örneğin:\n" +
                    "• Bugün hava nasıl?\n• WhatsApp'a kimler yazmış?\n• Ayşe'ye akşam geliyorum diye yaz\n" +
                    "• Son videoyu YouTube'a yükle\n• Yarın 7'ye alarm kur\n• Okul modu"
            )
        }
        AsistanServisi.gecmis.forEach { balonEkle(it.first, it.second) }
    }

    override fun mesajEklendi(rol: String, metin: String) {
        runOnUiThread { if (!uyuyor) balonEkle(rol, metin) }
    }

    override fun durumDegisti(d: Durum, aciklama: String) {
        runOnUiThread {
            durumYazi.text = aciklama
            val calisiyor = AsistanServisi.ornek?.ajan?.calisiyor == true
            gonderDugmesi.text = if (calisiyor) "⏹" else "➤"
            sesDugmesi.text = if (AsistanServisi.ornek?.sesliGorusme == true) "⏸" else "🎤"
            (sesDugmesi.background?.mutate() as? GradientDrawable)?.setColor(d.renk)
        }
    }

    private fun balonEkle(rol: String, metin: String) {
        val d = resources.displayMetrics.density
        fun px(v: Int) = (v * d).toInt()
        val tv = TextView(this).apply {
            text = metin
            textSize = if (rol == "sistem") 13f else 16f
            setTextIsSelectable(true)
            setLineSpacing(0f, 1.15f)
            setPadding(px(14), px(10), px(14), px(10))
            setTextColor(if (rol == "sistem") 0xFF9A9AB5.toInt() else 0xFFECECF5.toInt())
            if (rol != "sistem") {
                background = GradientDrawable().apply {
                    cornerRadius = px(18).toFloat()
                    setColor(if (rol == "kullanici") 0xFF5B3FD9.toInt() else 0xFF22223A.toInt())
                }
            }
        }
        val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            topMargin = px(6)
            gravity = when (rol) {
                "kullanici" -> Gravity.END
                "sistem" -> Gravity.CENTER_HORIZONTAL
                else -> Gravity.START
            }
            if (rol == "kullanici") marginStart = px(48) else if (rol == "asistan") marginEnd = px(48)
        }
        sohbet.addView(tv, lp)
        kaydirma.post { kaydirma.fullScroll(View.FOCUS_DOWN) }
    }

    // ------------------------------------------------------------------ onay (balon yoksa)

    fun onayGoster(baslik: String, aciklama: String, sadeceDokunma: Boolean, cevap: (Boolean) -> Unit): Boolean {
        onayKapat()
        val dlg = Dialog(this)
        dlg.setCancelable(false)
        dlg.setContentView(OnayKarti.olustur(this, baslik, aciklama, sadeceDokunma) { evet ->
            onayKapat(); cevap(evet)
        })
        dlg.window?.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
        dlg.show()
        onayDialog = dlg
        return true
    }

    fun onayKapat() {
        onayDialog?.dismiss()
        onayDialog = null
    }

    // ------------------------------------------------------------------ izinler

    private fun erisilebilirlikAcik(): Boolean {
        val acik = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: return false
        val bilesen = ComponentName(this, KontrolServisi::class.java).flattenToString()
        return acik.split(':').any { it.equals(bilesen, ignoreCase = true) }
    }

    private fun bildirimErisimiAcik(): Boolean {
        val acik = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        return acik.contains(packageName)
    }

    private fun izinVar(izin: String) = checkSelfPermission(izin) == PackageManager.PERMISSION_GRANTED

    private fun izinleriGoster() {
        izinPaneli.removeAllViews()
        if (uyuyor) return
        val video = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_VIDEO else Manifest.permission.READ_EXTERNAL_STORAGE
        if (NovaApp.ayarlar.apiAnahtari.isBlank()) izinSatiri("🔑 Claude API anahtarını gir", "Nova'nın düşünebilmesi için gerekli") { ayarlariGoster() }
        if (!erisilebilirlikAcik()) izinSatiri(
            "👆 Ekran kontrolünü aç", "Ayarlar'da Nova'yı bul ve aç. Açılmıyorsa: Uygulamalar › Nova › ⋮ › Kısıtlı ayarlara izin ver"
        ) { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        if (!izinVar(Manifest.permission.RECORD_AUDIO)) izinSatiri("🎤 Mikrofon izni", "Sesli görüşme için") {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
        }
        if (!bildirimErisimiAcik()) izinSatiri("🔔 Bildirimleri okuma", "\"WhatsApp'a kim yazmış?\" için") {
            startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
        if (Build.VERSION.SDK_INT >= 33 && !izinVar(Manifest.permission.POST_NOTIFICATIONS)) izinSatiri("📣 Bildirim gösterme", "Nova çalışırken görünsün") {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2)
        }
        if (!izinVar(Manifest.permission.READ_CONTACTS)) izinSatiri("👥 Rehber (isteğe bağlı)", "Kişilere WhatsApp mesajı için") {
            requestPermissions(arrayOf(Manifest.permission.READ_CONTACTS), 3)
        }
        if (!izinVar(video)) izinSatiri("🎬 Videolar (isteğe bağlı)", "YouTube'a video yüklemek için") {
            requestPermissions(arrayOf(video), 4)
        }
    }

    private fun izinSatiri(baslik: String, aciklama: String, tikla: () -> Unit) {
        val d = resources.displayMetrics.density
        val satir = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding((14 * d).toInt(), (10 * d).toInt(), (14 * d).toInt(), (10 * d).toInt())
            background = GradientDrawable().apply {
                cornerRadius = 14 * d; setColor(0xFF2A2140.toInt()); setStroke((1 * d).toInt(), 0xFF7C5CFF.toInt())
            }
            setOnClickListener { tikla() }
        }
        satir.addView(TextView(this).apply {
            text = baslik; textSize = 15f; setTextColor(Color.WHITE); setTypeface(typeface, Typeface.BOLD)
        })
        satir.addView(TextView(this).apply { text = aciklama; textSize = 12f; setTextColor(0xFFB8B8D0.toInt()) })
        izinPaneli.addView(satir, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = (6 * d).toInt()
        })
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        izinleriGoster()
        AsistanServisi.ornek?.onPlanaGec()
    }

    // ------------------------------------------------------------------ ayarlar

    private fun ayarlariGoster() {
        if (uyuyor) return
        val ayar = NovaApp.ayarlar
        val d = resources.displayMetrics.density
        fun px(v: Int) = (v * d).toInt()
        val kutu = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(px(20), px(8), px(20), px(8)) }
        fun etiket(s: String) = kutu.addView(TextView(this).apply {
            text = s; textSize = 13f; setTextColor(0xFFB8B8D0.toInt()); setPadding(0, px(12), 0, px(2))
        })
        fun alan(deger: String, ipucu: String, gizli: Boolean = false) = EditText(this).apply {
            setText(deger); hint = ipucu; setSingleLine()
            if (gizli) inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            kutu.addView(this)
        }

        etiket("Claude API anahtarı (console.anthropic.com → API Keys)")
        val api = alan(ayar.apiAnahtari, "sk-ant-…", gizli = true)
        etiket("Şehrin (hava durumu için)")
        val sehir = alan(ayar.sehir, "ör. İstanbul")
        etiket("Zekâ seviyesi")
        val grup = RadioGroup(this)
        val secenekler = listOf("low" to "Hızlı", "medium" to "Dengeli", "high" to "Derin düşünen (önerilen)")
        secenekler.forEachIndexed { i, (_, ad) -> grup.addView(RadioButton(this).apply { id = 100 + i; text = ad }) }
        grup.check(100 + secenekler.indexOfFirst { it.first == ayar.efor }.coerceAtLeast(0))
        kutu.addView(grup)
        val sesli = CheckBox(this).apply { text = "Yazdığım mesajlara da sesli cevap ver"; isChecked = ayar.sesliCevap }
        kutu.addView(sesli)
        etiket("GitHub token (video fabrikası için, sadece okuma izni yeterli)")
        val gh = alan(ayar.githubToken, "github_pat_…", gizli = true)
        etiket("Video fabrikası deposu")
        val repo = alan(ayar.githubRepo, "kullanici/depo")

        fun dugme(yazi: String, tikla: () -> Unit) = kutu.addView(TextView(this).apply {
            text = yazi; textSize = 15f; setTextColor(0xFF9D85FF.toInt()); setPadding(0, px(12), 0, px(4))
            setOnClickListener { tikla() }
        })
        dugme("🆕 Yeni sohbet başlat") { AsistanServisi.ornek?.yeniSohbet() }
        dugme("📜 İşlem kaydını göster") { bilgiGoster("İşlem kaydı", NovaApp.kayit.son(150)) }
        dugme("🧠 Nova'nın hatırladıkları") {
            val n = NovaApp.ayarlar.notlar()
            bilgiGoster("Notlar", if (n.isEmpty()) "Henüz not yok." else n.mapIndexed { i, s -> "$i. $s" }.joinToString("\n"))
        }
        dugme("🗑 Tüm notları sil") { NovaApp.ayarlar.notlariKaydet(emptyList()) }
        dugme("🔒 Verdiğim tüm erişim izinlerini geri al") { NovaApp.ayarlar.izinleriKaldir() }
        dugme("ℹ️ Uygulama bilgisi (izinler)") {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
        }

        AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
            .setTitle("⚙️ Ayarlar")
            .setView(ScrollView(this).apply { addView(kutu) })
            .setPositiveButton("Kaydet") { _, _ ->
                ayar.apiAnahtari = api.text.toString()
                ayar.sehir = sehir.text.toString()
                ayar.efor = secenekler[(grup.checkedRadioButtonId - 100).coerceIn(0, 2)].first
                ayar.sesliCevap = sesli.isChecked
                ayar.githubToken = gh.text.toString()
                ayar.githubRepo = repo.text.toString()
                izinleriGoster()
            }
            .setNegativeButton("Kapat", null)
            .show()
    }

    private fun bilgiGoster(baslik: String, metin: String) {
        AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
            .setTitle(baslik)
            .setView(ScrollView(this).apply {
                addView(TextView(this@MainActivity).apply {
                    text = metin; textSize = 12f; setTextIsSelectable(true)
                    val p = (16 * resources.displayMetrics.density).toInt(); setPadding(p, p, p, p)
                })
            })
            .setPositiveButton("Tamam", null)
            .show()
    }
}
