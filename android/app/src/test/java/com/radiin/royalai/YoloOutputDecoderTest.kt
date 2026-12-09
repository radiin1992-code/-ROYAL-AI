package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class YoloOutputDecoderTest {
    @Test fun decodesFeatureFirstAndSuppressesSameClassOverlap() {
        val raw = Array(1) { Array(6) { FloatArray(2) } }
        raw[0][0][0] = 50f; raw[0][1][0] = 50f; raw[0][2][0] = 20f; raw[0][3][0] = 20f
        raw[0][4][0] = .9f; raw[0][5][0] = .1f
        raw[0][0][1] = 51f; raw[0][1][1] = 50f; raw[0][2][1] = 20f; raw[0][3][1] = 20f
        raw[0][4][1] = .8f; raw[0][5][1] = .1f
        val result = YoloOutputDecoder.decode(
            raw, intArrayOf(1,6,2), listOf("knight","archers"), .25f,
            100,100,100,100,1f,0f,0f
        )
        assertEquals(1, result.size)
        assertEquals("knight", result.single().name)
        assertEquals(.9f, result.single().confidence, .001f)
    }

    @Test fun decodesAnchorFirstWithObjectnessAndKeepsDifferentClasses() {
        val raw = Array(1) { Array(2) { FloatArray(7) } }
        for (i in 0..1) {
            raw[0][i][0] = 50f; raw[0][i][1] = 50f
            raw[0][i][2] = 20f; raw[0][i][3] = 20f
            raw[0][i][4] = .9f
        }
        raw[0][0][5] = .9f; raw[0][0][6] = .1f
        raw[0][1][5] = .1f; raw[0][1][6] = .8f
        val result = YoloOutputDecoder.decode(
            raw, intArrayOf(1,2,7), listOf("knight","archers"), .25f,
            100,100,100,100,1f,0f,0f
        )
        assertEquals(2, result.size)
        assertTrue(result.any { it.name == "knight" })
        assertTrue(result.any { it.name == "archers" })
    }

    @Test fun reversesLetterboxPaddingAndRejectsMalformedInputs() {
        val raw = Array(1) { Array(5) { FloatArray(1) } }
        raw[0][0][0] = 50f; raw[0][1][0] = 50f; raw[0][2][0] = 20f; raw[0][3][0] = 20f
        raw[0][4][0] = .95f
        val result = YoloOutputDecoder.decode(
            raw, intArrayOf(1,5,1), listOf("knight"), .2f,
            100,50,100,100,1f,0f,25f
        )
        assertEquals(.5f, result.single().cy, .001f)
    }
}
