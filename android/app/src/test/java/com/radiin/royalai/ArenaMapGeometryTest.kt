package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ArenaMapGeometryTest {
    @Test fun classifiesOwnAndEnemyLanes() {
        assertEquals(ArenaZone.OWN_BACK, ArenaMapGeometry.locate(0.25f, 0.80f)?.zone)
        assertEquals(ArenaLane.LEFT, ArenaMapGeometry.locate(0.25f, 0.80f)?.lane)
        assertEquals(ArenaZone.ENEMY_BACK, ArenaMapGeometry.locate(0.75f, 0.15f)?.zone)
        assertEquals(ArenaLane.RIGHT, ArenaMapGeometry.locate(0.75f, 0.15f)?.lane)
    }

    @Test fun marksRiverAndOutsideAsNonPlayable() {
        assertEquals(ArenaZone.RIVER, ArenaMapGeometry.locate(0.25f, 0.50f)?.zone)
        assertTrue(ArenaMapGeometry.locate(0.25f, 0.50f)!!.onPlayableGround)
        assertFalse(ArenaMapGeometry.locate(0.50f, 0.50f)!!.onPlayableGround)
        assertEquals(ArenaZone.OUTSIDE, ArenaMapGeometry.locate(0.25f, 0.97f)?.zone)
    }

    @Test fun validatesOrdinaryTroopPlacementOnlyOnOwnGround() {
        assertTrue(ArenaMapGeometry.isLegalPlacement(0.25f, 0.70f))
        assertFalse(ArenaMapGeometry.isLegalPlacement(0.25f, 0.20f))
        assertTrue(ArenaMapGeometry.isLegalPlacement(0.50f, 0.70f))
        assertFalse(ArenaMapGeometry.isLegalPlacement(Float.NaN, 0.7f))
    }

    @Test fun rejectsCoordinatesOutsideNormalizedFrame() {
        assertNull(ArenaMapGeometry.locate(-0.1f, 0.5f))
        assertNull(ArenaMapGeometry.locate(0.5f, 1.1f))
    }
}
