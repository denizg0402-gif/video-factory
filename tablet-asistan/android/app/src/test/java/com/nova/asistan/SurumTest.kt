package com.nova.asistan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class SurumTest {
    private val yanit = """
        {"tag_name":"nova-apk","assets":[
          {"name":"Nova-Asistan.apk","url":"https://api.github.com/repos/a/b/releases/assets/1","size":2300000},
          {"name":"nova-surum.json","url":"https://api.github.com/repos/a/b/releases/assets/2","size":200}
        ]}
    """.trimIndent()
    private val sha = "a".repeat(64)

    @Test fun cozumleme() {
        val s = Surum.coz(yanit, """{"versionCode":42,"versionName":"2.0.42","sha256":"$sha","notlar":"Hafıza eklendi"}""")!!
        assertEquals(42L, s.kod)
        assertEquals("https://api.github.com/repos/a/b/releases/assets/1", s.apkAdresi)
        assertTrue(s.dahaYeniMi(41))
        assertFalse(s.dahaYeniMi(42))
        assertEquals("https://api.github.com/repos/a/b/releases/assets/2", Surum.bilgiDosyasiAdresi(yanit))
    }

    @Test fun bozukBilgiReddedilir() {
        assertNull(Surum.coz(yanit, """{"versionCode":42,"sha256":"kisa"}"""))
        assertNull(Surum.coz(yanit, """{"sha256":"$sha"}"""))
        assertNull(Surum.coz("""{"assets":[]}""", """{"versionCode":42,"sha256":"$sha"}"""))
        assertNull(Surum.coz("bozuk", "bozuk"))
    }

    @Test fun sha256Hesabi() {
        val f = File.createTempFile("nova", ".bin")
        f.writeText("abc")
        assertEquals("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", Surum.sha256(f))
        f.delete()
    }
}
