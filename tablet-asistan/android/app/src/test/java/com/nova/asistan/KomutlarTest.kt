package com.nova.asistan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KomutlarTest {
    @Test fun okulModuKomutlari() {
        for (s in listOf("okul modu", "Okul modu.", "OKUL MODU", "Nova, okul moduna geç", "okul modunu aç",
            "okul moduna geç lütfen", "Okul Modu Aç", "okula gidiyorum", " okul modu! ")) {
            assertTrue("'$s' okul modu açmalı", Komutlar.okulModu(s))
        }
        for (s in listOf("okul modu nedir", "okul modunda ne yapıyorsun", "okul modu nasıl çalışır?", "okul", "yarın okul var mı")) {
            assertFalse("'$s' okul modu açmamalı", Komutlar.okulModu(s))
        }
    }

    @Test fun veda() {
        assertTrue(Komutlar.veda("Görüşürüz"))
        assertTrue(Komutlar.veda("görüşürüz!"))
        assertTrue(Komutlar.veda("tamam bu kadar"))
        assertFalse(Komutlar.veda("kapat şu uygulamayı"))
        assertFalse(Komutlar.veda("görüşürüz diye yaz Ayşe'ye"))
    }

    @Test fun sesliCevap() {
        assertEquals(true, Komutlar.sesliCevap("Evet"))
        assertEquals(true, Komutlar.sesliCevap("tamam gönder"))
        assertEquals(false, Komutlar.sesliCevap("HAYIR"))
        assertEquals(false, Komutlar.sesliCevap("hayır gönderme"))
        assertEquals(false, Komutlar.sesliCevap("evet, yok hayır iptal"))
        assertEquals(null, Komutlar.sesliCevap("bilmiyorum"))
        assertEquals(null, Komutlar.sesliCevap(null))
    }

    @Test fun dur() {
        assertTrue(Komutlar.dur("Dur"))
        assertTrue(Komutlar.dur("Nova dur!"))
        assertFalse(Komutlar.dur("durum nedir"))
    }
}
