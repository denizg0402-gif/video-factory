package com.nova.asistan

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GizleTest {

    @Test fun kartNumarasi() {
        val t = Gizle.temizle("Kart: 4111 1111 1111 1111 son")
        assertFalse(t.contains("4111"))
        assertTrue(t.contains("[KART NO GİZLENDİ]"))
        // Luhn tutmayan uzun sayı (ör. sipariş no) gizlenmez
        assertEquals("Sipariş 1234567890123", Gizle.temizle("Sipariş 1234567890123"))
    }

    @Test fun iban() {
        assertTrue(Gizle.temizle("IBAN: TR33 0006 1005 1978 6457 8413 26").contains("[IBAN GİZLENDİ]"))
        assertTrue(Gizle.temizle("tr330006100519786457841326").contains("[IBAN GİZLENDİ]"))
        assertTrue(Gizle.temizle("DE89 3704 0044 0532 0130 00").contains("[IBAN GİZLENDİ]"))
        assertTrue(Gizle.ibanGecerli("GB82WEST12345698765432"))
        assertFalse(Gizle.ibanGecerli("GB82WEST12345698765433"))
    }

    @Test fun tcKimlik() {
        assertTrue(Gizle.tcGecerli("10000000146"))
        assertFalse(Gizle.tcGecerli("10000000145"))
        assertTrue(Gizle.temizle("TC: 10000000146").contains("[TC NO GİZLENDİ]"))
        assertEquals("Tel 12345678901", Gizle.temizle("Tel 12345678901"))
    }

    @Test fun dogrulamaKodlari() {
        assertFalse(Gizle.temizle("Doğrulama kodunuz: 482913").contains("482913"))
        assertFalse(Gizle.temizle("DOĞRULAMA KODU 4829").contains("4829"))
        assertFalse(Gizle.temizle("Your verification code is 771204").contains("771204"))
        assertFalse(Gizle.temizle("Tek kullanımlık şifreniz 5521").contains("5521"))
        // Bağlamsız sayılar (yıl, fiyat) kalır
        assertEquals("Bugün 7 Aralık 2026", Gizle.temizle("Bugün 7 Aralık 2026"))
        // Bağlam kelimesinden uzaktaki sayı kalır
        val uzun = "Claude Code ile çalışıyorum. " + "x".repeat(80) + " Yıl 2026"
        assertTrue(Gizle.temizle(uzun).contains("2026"))
    }

    @Test fun cvvVeSifre() {
        assertFalse(Gizle.temizle("CVV: 123").contains("123"))
        assertFalse(Gizle.temizle("ŞİFRE: gizli123").contains("gizli123"))
        assertFalse(Gizle.temizle("password=hunter2").contains("hunter2"))
        assertFalse(Gizle.temizle("SKT 08/29").contains("08/29"))
    }

    @Test fun hassasMi() {
        assertTrue(Gizle.hassasMi("4111-1111-1111-1111"))
        assertTrue(Gizle.hassasMi("Şifre: abc"))
        assertFalse(Gizle.hassasMi("Akşam 7'de geliyorum"))
        assertFalse(Gizle.hassasMi("2026 yılında 3 video"))
    }

    @Test fun bosVeNormalMetin() {
        assertEquals("", Gizle.temizle(""))
        val s = "Merhaba! Bugün hava 12°C, yarın yağmur var."
        assertEquals(s, Gizle.temizle(s))
    }
}
