package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HandCardRecognizerTest {
    @Test fun assignsDetectedCardsToFourFixedSlots() {
        val result = HandCardRecognizer().assignDetections(
            listOf(
                HandCardDetection("Knight", .95f, .311f, .5f),
                HandCardDetection("Fireball", .93f, .498f, .5f),
                HandCardDetection("Zap", .91f, .687f, .5f),
                HandCardDetection("Giant", .90f, .875f, .5f)
            ),
            canonicalize = { it.lowercase() }
        )
        assertEquals(listOf("knight", "fireball", "zap", "giant"), result.map { it.card })
    }

    @Test fun leavesMissingSlotsUnknownRatherThanInventingCards() {
        val result = HandCardRecognizer().assignDetections(
            listOf(HandCardDetection("Knight", .95f, .311f, .5f)),
            canonicalize = { it.lowercase() }
        )
        assertEquals("knight", result[0].card)
        assertNull(result[1].card)
        assertNull(result[2].card)
        assertNull(result[3].card)
    }


    @Test fun ignoresNonPlayableDetectorLabels() {
        val result = HandCardRecognizer().assignDetections(
            listOf(
                HandCardDetection("unknown_card", .99f, .311f, .5f),
                HandCardDetection("Knight", .92f, .498f, .5f)
            ),
            canonicalize = { if (it == "unknown_card") "" else it.lowercase() }
        )
        assertNull(result[0].card)
        assertEquals("knight", result[1].card)
        assertNull(result[2].card)
        assertNull(result[3].card)
    }

    @Test fun rejectsInvalidAndOutOfCropDetections() {
        val result = HandCardRecognizer().assignDetections(
            listOf(
                HandCardDetection("bad", Float.NaN, .498f, .5f),
                HandCardDetection("outside", .9f, .498f, .99f)
            ),
            canonicalize = { it.lowercase() }
        )
        assertEquals(4, result.size)
        assertEquals(0, result.count { it.card != null })
    }
}
