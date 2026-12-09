package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TroopSideClassifierTest {
    private fun classify(color: Int): String? =
        TroopSideClassifier.classifyPixels(800, 400, .25f, .4f, .75f, .7f) { _, _ -> color }

    @Test fun identifiesDominantBlueHealthBar() {
        assertEquals("blue", classify(0xFF0000FF.toInt()))
    }

    @Test fun identifiesDominantRedHealthBar() {
        assertEquals("red", classify(0xFFFF0000.toInt()))
    }

    @Test fun rejectsInvalidBoxesAndAmbiguousPixels() {
        assertNull(TroopSideClassifier.classifyPixels(800,400,.8f,.4f,.2f,.7f) { _,_ -> 0xFF0000FF.toInt() })
        assertNull(TroopSideClassifier.classifyPixels(800,400,Float.NaN,.4f,.7f,.7f) { _,_ -> 0xFF0000FF.toInt() })
        assertNull(classify(0xFF808080.toInt()))
    }
}
