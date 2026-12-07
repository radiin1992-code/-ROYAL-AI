package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreenGeometryTest {
    @Test
    fun mapsFourHandSlotsToTheirCalibratedCenters() {
        val width = 1080
        val height = 2400
        val points = (0..3).map { ScreenGeometry.cardCenter(width, height, it)!! }
        assertEquals(width * 0.311f, points[0].x, 0.01f)
        assertEquals(width * 0.498f, points[1].x, 0.01f)
        assertEquals(width * 0.687f, points[2].x, 0.01f)
        assertEquals(width * 0.875f, points[3].x, 0.01f)
        assertTrue(points.zipWithNext().all { (left, right) -> left.x < right.x })
        points.forEach { assertEquals(height * 0.91f, it.y, 0.01f) }
    }

    @Test
    fun transformsNormalizedArenaCoordinatesUsingScreenshotDimensions() {
        val point = ScreenGeometry.arenaTarget(1080, 2400, 0.25f, 0.68f)
        assertNotNull(point)
        assertEquals(270f, point!!.x, 0.01f)
        assertEquals(1632f, point.y, 0.1f)
    }

    @Test
    fun rejectsLandscapeAndUndersizedFrames() {
        assertNull(ScreenGeometry.cardCenter(2400, 1080, 0))
        assertNull(ScreenGeometry.arenaTarget(2400, 1080, 0.5f, 0.5f))
        assertNull(ScreenGeometry.cardCenter(200, 400, 0))
        assertNull(ScreenGeometry.arenaTarget(200, 400, 0.5f, 0.5f))
    }

    @Test
    fun rejectsInvalidSlotsAndUnsafeTargets() {
        assertNull(ScreenGeometry.cardCenter(1080, 2400, -1))
        assertNull(ScreenGeometry.cardCenter(1080, 2400, 4))
        assertNull(ScreenGeometry.arenaTarget(1080, 2400, Float.NaN, 0.5f))
        assertNull(ScreenGeometry.arenaTarget(1080, 2400, 0.5f, Float.POSITIVE_INFINITY))
        assertNull(ScreenGeometry.arenaTarget(1080, 2400, 0.5f, 0.95f))
        assertNull(ScreenGeometry.arenaTarget(1080, 2400, 0.01f, 0.5f))
    }
}
