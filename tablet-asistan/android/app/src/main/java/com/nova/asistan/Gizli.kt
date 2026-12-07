package com.nova.asistan

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * API anahtarı ve GitHub token'ı Android Keystore'daki donanım destekli bir anahtarla
 * (AES-256-GCM) şifrelenerek saklanır. Anahtar cihazdan dışarı çıkarılamaz; yedeklerden
 * veya dosya kopyalarından token okunamaz.
 */
object Gizli {
    private const val ANAHTAR_ADI = "nova_gizli_v1"
    private const val ONEK = "g1:"

    private fun anahtar(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getEntry(ANAHTAR_ADI, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        kg.init(
            KeyGenParameterSpec.Builder(ANAHTAR_ADI, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return kg.generateKey()
    }

    fun sifrele(acik: String): String {
        if (acik.isEmpty()) return ""
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, anahtar())
        val veri = c.doFinal(acik.toByteArray(Charsets.UTF_8))
        return ONEK + Base64.encodeToString(c.iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(veri, Base64.NO_WRAP)
    }

    /** Şifreli değilse (eski sürümden kalma) olduğu gibi döner; çözülemezse boş döner. */
    fun coz(saklanan: String): String {
        if (saklanan.isEmpty()) return ""
        if (!saklanan.startsWith(ONEK)) return saklanan
        return try {
            val parca = saklanan.removePrefix(ONEK).split(':')
            val c = Cipher.getInstance("AES/GCM/NoPadding")
            c.init(Cipher.DECRYPT_MODE, anahtar(), GCMParameterSpec(128, Base64.decode(parca[0], Base64.NO_WRAP)))
            String(c.doFinal(Base64.decode(parca[1], Base64.NO_WRAP)), Charsets.UTF_8)
        } catch (e: Exception) {
            NovaApp.kayit.hata("Gizli bilgi çözülemedi", e)
            ""
        }
    }

    fun sifreliMi(s: String) = s.startsWith(ONEK)
}
