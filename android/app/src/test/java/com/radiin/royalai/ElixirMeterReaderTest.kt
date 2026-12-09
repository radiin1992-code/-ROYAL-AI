package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class ElixirMeterReaderTest {
    private val reader = ElixirMeterReader()

    @Test fun readsFullyFilledSyntheticMeterAsTen() {
        val result = reader.readPixels(1000, 500) { _, _ -> 0xFFFF00FF.toInt() }
        assertEquals(10, result.value)
        assertNotNull(result.filledPixelRatio)
        assertEquals("heuristic_reading", result.status)
    }

    @Test fun readsEmptySyntheticMeterAsZero() {
        val result = reader.readPixels(1000, 500) { _, _ -> 0xFF1E32B4.toInt() }
        assertEquals(0, result.value)
    }

    @Test fun rejectsPortraitOrSmallFrames() {
        assertNull(reader.readPixels(500, 1000) { _, _ -> 0xFFFF00FF.toInt() }.value)
        assertNull(reader.readPixels(400, 200) { _, _ -> 0xFFFF00FF.toInt() }.value)
    }

    @Test fun rejectsFramesWithoutRecognizableMeterPixels() {
        val result = reader.readPixels(1000, 500) { _, _ -> 0xFF202020.toInt() }
        assertNull(result.value)
        assertEquals("insufficient_bar_pixels", result.status)
    }
}
