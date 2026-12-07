package com.nova.asistan

import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.os.Build
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * OTOMATİK GÜNCELLEME
 *
 * GitHub'daki "nova-apk" sürümünü kontrol eder; yeni sürüm varsa indirir ve kurar.
 * Güvenlik kontrolleri (hepsi geçmeden kurulum yapılmaz):
 *  1. Kaynak sabittir (bu deponun nova-apk sürümü); yapay zekâ veya ayarlar değiştiremez.
 *  2. İndirilen dosyanın SHA-256 özeti nova-surum.json'daki ile aynı olmalı.
 *  3. APK'nın paket adı Nova olmalı ve sürüm numarası şimdikinden büyük olmalı.
 *  4. APK, şu an kurulu Nova ile AYNI imza anahtarıyla imzalanmış olmalı.
 *     (Android de bunu ayrıca zorunlu tutar; farklı imzalı bir APK Nova'nın üzerine kurulamaz.)
 *
 * İlk otomatik güncellemede Android bir kez "Güncelle" onayı ister (Nova'yı tarayıcıdan
 * kurduğun için). Sonraki güncellemeler Android 12 ve sonrasında sessizce kurulur.
 */
object Guncelleyici {
    const val DEPO = "denizg0402-gif/video-factory"
    private const val ETIKET = "nova-apk"
    private const val KONTROL_ARALIGI = 3 * 3600_000L
    private const val EYLEM_SONUC = "com.nova.asistan.GUNCELLEME_SONUCU"
    private const val BILDIRIM_NO = 31

    private val yurutucu = Executors.newSingleThreadExecutor()
    private val calisiyor = AtomicBoolean(false)

    @Volatile
    var sonDurum: String = ""
        private set

    fun mevcutKod(ctx: Context): Long =
        ctx.packageManager.getPackageInfo(ctx.packageName, 0).longVersionCode

    fun mevcutAd(ctx: Context): String =
        ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "?"

    /** Servis açılırken ve birkaç saatte bir çağrılır; çok sık kontrol etmez. */
    fun arkaPlandaKontrol(ctx: Context) {
        val ayar = NovaApp.ayarlar
        if (!ayar.otomatikGuncelle || ayar.okulModu) return
        if (System.currentTimeMillis() - ayar.sonGuncellemeKontrolu < KONTROL_ARALIGI) return
        kontrolEtVeKur(ctx.applicationContext, sessiz = true) {}
    }

    /**
     * Güncellemeyi kontrol eder; yeni sürüm varsa indirip kurar. sonuc ana iş parçacığında
     * değil, arka planda çağrılır.
     */
    fun kontrolEtVeKur(ctx: Context, sessiz: Boolean, sonuc: (String) -> Unit) {
        if (!calisiyor.compareAndSet(false, true)) {
            sonuc("Güncelleme zaten kontrol ediliyor."); return
        }
        yurutucu.execute {
            val mesaj = try {
                calistir(ctx)
            } catch (e: Exception) {
                "Güncelleme kontrol edilemedi: ${e.message ?: e.javaClass.simpleName}"
            } finally {
                calisiyor.set(false)
            }
            sonDurum = mesaj
            NovaApp.kayit.yaz("GÜNCELLE $mesaj")
            if (!sessiz || mesaj.startsWith("Yeni sürüm") || mesaj.startsWith("GÜVENLİK")) sonuc(mesaj)
        }
    }

    /** Arka plan iş parçacığında çalışır. */
    fun calistir(ctx: Context): String {
        val ayar = NovaApp.ayarlar
        ayar.sonGuncellemeKontrolu = System.currentTimeMillis()
        val token = ayar.githubToken
        val yanit = GitHub.json("https://api.github.com/repos/$DEPO/releases/tags/$ETIKET", token)
        val bilgiAdresi = Surum.bilgiDosyasiAdresi(yanit) ?: return "Sürüm bilgisi bulunamadı."
        val surum = Surum.coz(yanit, GitHub.indirMetin(bilgiAdresi, token, 20_000))
            ?: return "Sürüm bilgisi okunamadı."
        val mevcut = mevcutKod(ctx)
        if (!surum.dahaYeniMi(mevcut)) return "Nova güncel (sürüm ${mevcutAd(ctx)})."

        val apk = File(ctx.cacheDir, "guncelleme/Nova-${surum.kod}.apk")
        apk.parentFile?.listFiles()?.forEach { it.delete() }
        apk.parentFile?.mkdirs()
        GitHub.indir(surum.apkAdresi, token) { akis, _ ->
            apk.outputStream().use { cikis -> akis.copyTo(cikis, 64 * 1024) }
        }
        dogrula(ctx, apk, surum)?.let {
            apk.delete()
            return "GÜVENLİK: Güncelleme reddedildi — $it"
        }
        kur(ctx, apk, surum)
        return "Yeni sürüm (${surum.ad}) indirildi ve kuruluyor. Nova birkaç saniye içinde yeniden başlayacak."
    }

    /** Hata varsa açıklamasını, her şey doğruysa null döner. */
    private fun dogrula(ctx: Context, apk: File, surum: Surum): String? {
        if (surum.apkBoyutu > 0 && apk.length() != surum.apkBoyutu) return "dosya boyutu tutmuyor"
        if (Surum.sha256(apk) != surum.sha256) return "dosyanın SHA-256 özeti tutmuyor (bozuk veya değiştirilmiş)"
        val pm = ctx.packageManager
        val bayrak = PackageManager.GET_SIGNING_CERTIFICATES
        val yeni: PackageInfo = pm.getPackageArchiveInfo(apk.path, bayrak) ?: return "APK okunamadı"
        if (yeni.packageName != ctx.packageName) return "farklı bir uygulama (${yeni.packageName})"
        if (yeni.longVersionCode <= mevcutKod(ctx)) return "sürüm daha eski veya aynı"
        val kurulu = pm.getPackageInfo(ctx.packageName, bayrak)
        val a = imzalar(kurulu)
        val b = imzalar(yeni)
        if (a.isEmpty() || b.isEmpty() || a != b) return "imza anahtarı farklı"
        return null
    }

    private fun imzalar(p: PackageInfo): Set<String> {
        val si = p.signingInfo ?: return emptySet()
        val liste = if (si.hasMultipleSigners()) si.apkContentsSigners else si.signingCertificateHistory
        return liste?.map { s ->
            java.security.MessageDigest.getInstance("SHA-256").digest(s.toByteArray()).joinToString("") { "%02x".format(it) }
        }?.toSet() ?: emptySet()
    }

    private fun kur(ctx: Context, apk: File, surum: Surum) {
        val yukleyici = ctx.packageManager.packageInstaller
        val parametre = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        parametre.setAppPackageName(ctx.packageName)
        parametre.setSize(apk.length())
        if (Build.VERSION.SDK_INT >= 31) {
            parametre.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
        }
        val no = yukleyici.createSession(parametre)
        yukleyici.openSession(no).use { oturum ->
            oturum.openWrite("Nova.apk", 0, apk.length()).use { cikis ->
                apk.inputStream().use { it.copyTo(cikis, 64 * 1024) }
                oturum.fsync(cikis)
            }
            val niyet = Intent(ctx, Alici::class.java).setAction(EYLEM_SONUC).putExtra("surum", surum.ad)
            val bekleyen = PendingIntent.getBroadcast(
                ctx, no, niyet,
                PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
            )
            NovaApp.kayit.yaz("GÜNCELLE ${surum.ad} kuruluyor")
            oturum.commit(bekleyen.intentSender)
        }
    }

    fun bildir(ctx: Context, baslik: String, metin: String, niyet: PendingIntent?) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        val b = Notification.Builder(ctx, NovaApp.KANAL_UYARI)
            .setSmallIcon(R.drawable.ic_on_plan)
            .setContentTitle(baslik)
            .setContentText(metin)
            .setStyle(Notification.BigTextStyle().bigText(metin))
            .setAutoCancel(true)
        if (niyet != null) b.setContentIntent(niyet)
        try {
            nm.notify(BILDIRIM_NO, b.build())
        } catch (_: SecurityException) {
        }
    }

    /** Kurulum sonucu (PackageInstaller'dan gelir). */
    class Alici : BroadcastReceiver() {
        override fun onReceive(ctx: Context, intent: Intent) {
            val durum = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
            val surum = intent.getStringExtra("surum") ?: ""
            when (durum) {
                PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                    @Suppress("DEPRECATION")
                    val onayEkrani = (if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                    else intent.getParcelableExtra(Intent.EXTRA_INTENT)) ?: return
                    onayEkrani.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    NovaApp.kayit.yaz("GÜNCELLE $surum için Android onayı bekleniyor")
                    val bekleyen = PendingIntent.getActivity(ctx, 0, onayEkrani, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
                    bildir(ctx, "Nova güncellemesi hazır ($surum)", "Kurmak için dokun ve 'Güncelle'ye bas. Bu onay sadece ilk seferde gerekir.", bekleyen)
                    try {
                        ctx.startActivity(onayEkrani)
                    } catch (_: Exception) {
                    }
                }
                PackageInstaller.STATUS_SUCCESS -> NovaApp.kayit.yaz("GÜNCELLE $surum kuruldu")
                else -> {
                    val mesaj = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "bilinmeyen hata ($durum)"
                    NovaApp.kayit.yaz("GÜNCELLE $surum kurulamadı: $mesaj")
                    if (durum != PackageInstaller.STATUS_FAILURE_ABORTED) {
                        bildir(ctx, "Nova güncellemesi kurulamadı", mesaj, null)
                    }
                }
            }
        }
    }

    /** Güncelleme kurulduktan sonra Nova'yı yeniden başlatır (okul modu kapalıysa). */
    class YenidenBaslat : BroadcastReceiver() {
        override fun onReceive(ctx: Context, intent: Intent) {
            if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
            NovaApp.kayit.yaz("GÜNCELLE Nova ${mevcutAd(ctx)} sürümüne güncellendi")
            File(ctx.cacheDir, "guncelleme").deleteRecursively()
            if (NovaApp.ayarlar.okulModu || !NovaApp.ayarlar.calisiyordu) return
            try {
                AsistanServisi.baslat(ctx)
            } catch (e: Exception) {
                NovaApp.kayit.hata("Güncelleme sonrası başlatılamadı", e)
            }
        }
    }
}
