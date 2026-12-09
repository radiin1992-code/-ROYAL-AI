package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TowerDetectorTest {
    @Test fun identifiesTowerKindAndExplicitSide() {
        val result = TowerDetector.detect(listOf(
            DetectedTowerBox("blue_princess_tower", .95f, .2f, .2f, .3f, .3f),
            DetectedTowerBox("red_king_tower", .93f, .7f, .1f, .8f, .2f)
        ))
        assertEquals("blue", result[0].side)
        assertEquals("princess", result[0].type)
        assertEquals("red", result[1].side)
        assertEquals("king", result[1].type)
    }

    @Test fun keepsUnknownSideUnknownAndRejectsBadBoxes() {
        val result = TowerDetector.detect(listOf(
            DetectedTowerBox("tower", .9f, .2f, .2f, .3f, .3f),
            DetectedTowerBox("broken", .9f, .4f, .2f, .3f, .3f)
        ))
        assertNull(result[0].side)
        assertTrue(result.none { it.name == "broken" })
    }
}
