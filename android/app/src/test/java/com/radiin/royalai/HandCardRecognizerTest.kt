package com.radiin.royalai

import android.graphics.Bitmap
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HandCardRecognizerTest {
    @Test fun assignsDetectedCardsToFourFixedSlots() {
        val frame = Bitmap.createBitmap(1000, 500, Bitmap.Config.ARGB_8888)
        try {
            val result = HandCardRecognizer().recognize(
                frame,
                detect = {
                    listOf(
                        HandCardDetection("Knight", .95f, .311f, .5f),
                        HandCardDetection("Fireball", .93f, .498f, .5f),
                        HandCardDetection("Zap", .91f, .687f, .5f),
                        HandCardDetection("Giant", .90f, .875f, .5f)
                    )
                },
                canonicalize = { it.lowercase() }
            )
            assertEquals(listOf("knight", "fireball", "zap", "giant"), result.map { it.card })
        } finally { frame.recycle() }
    }

    @Test fun leavesMissingSlotsUnknownRatherThanInventingCards() {
        val frame = Bitmap.createBitmap(1000, 500, Bitmap.Config.ARGB_8888)
        try {
            val result = HandCardRecognizer().recognize(
                frame,
                detect = { listOf(HandCardDetection("Knight", .95f, .311f, .5f)) },
                canonicalize = { it.lowercase() }
            )
            assertEquals("knight", result[0].card)
            assertNull(result[1].card)
            assertNull(result[2].card)
            assertNull(result[3].card)
        } finally { frame.recycle() }
    }

    @Test fun rejectsPortraitFrames() {
        val frame = Bitmap.createBitmap(500, 1000, Bitmap.Config.ARGB_8888)
        try {
            val result = HandCardRecognizer().recognize(frame, { emptyList() }, { it })
            assertEquals(4, result.size)
            assertEquals(0, result.count { it.card != null })
        } finally { frame.recycle() }
    }
}
