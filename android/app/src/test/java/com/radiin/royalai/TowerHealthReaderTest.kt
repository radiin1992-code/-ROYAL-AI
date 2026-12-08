package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TowerHealthReaderTest {
    @Test fun parsesNearbyTowerHealthNumber() {
        val result = TowerHealthReader.parse(
            listOf(TowerTextCandidate("2,736", 500, 180)),
            500, 200, 1000, 500
        )
        assertEquals(2736, result.hitPoints)
        assertEquals("tower_hp_ocr_parsed", result.status)
    }

    @Test fun ignoresNumbersFarFromTower() {
        val result = TowerHealthReader.parse(
            listOf(TowerTextCandidate("2,736", 950, 450)),
            500, 200, 1000, 500
        )
        assertNull(result.hitPoints)
        assertEquals("tower_hp_ocr_not_found", result.status)
    }

    @Test fun rejectsAmbiguousNearbyValues() {
        val result = TowerHealthReader.parse(
            listOf(TowerTextCandidate("2,736", 500, 200), TowerTextCandidate("2,500", 510, 205)),
            500, 200, 1000, 500
        )
        assertNull(result.hitPoints)
        assertEquals("ambiguous_tower_hp_ocr", result.status)
    }
}
