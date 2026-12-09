package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UnitDetectorTest {
    @Test fun resolvesExplicitOwnershipAndFiltersOutOfArena() {
        val result = UnitDetector().detect(
            listOf(
                DetectedUnitBox("ally_knight", .95f, .1f, .5f, .2f, .7f),
                DetectedUnitBox("enemy_archers", .91f, .7f, .5f, .8f, .7f),
                DetectedUnitBox("unknown", .9f, .1f, .9f, .2f, .98f)
            ),
            normalizeName = { it.removePrefix("ally_").removePrefix("enemy_") },
            classifySide = { null }
        )
        assertEquals(2, result.size)
        assertEquals("blue", result[0].side)
        assertEquals("red", result[1].side)
        assertEquals("knight", result[0].name)
    }

    @Test fun rejectsUnknownOwnershipInsteadOfGuessingByArenaHalf() {
        val result = UnitDetector().detect(
            listOf(DetectedUnitBox("unknown", .9f, .1f, .2f, .2f, .4f)),
            normalizeName = { it },
            classifySide = { null }
        )
        assertTrue(result.isEmpty())
    }
}
