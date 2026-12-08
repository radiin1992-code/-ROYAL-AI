package com.radiin.royalai

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Color
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TroopSideClassifierTest {
    private fun frame(color: Int): Bitmap = Bitmap.createBitmap(800, 400, Bitmap.Config.ARGB_8888).also {
        Canvas(it).drawRect(200f, 130f, 600f, 160f, Paint().apply { this.color = color })
    }

    @Test fun identifiesDominantBlueHealthBar() {
        val bitmap = frame(Color.BLUE)
        try { assertEquals("blue", TroopSideClassifier.classify(bitmap, .25f, .4f, .75f, .7f)) }
        finally { bitmap.recycle() }
    }

    @Test fun identifiesDominantRedHealthBar() {
        val bitmap = frame(Color.RED)
        try { assertEquals("red", TroopSideClassifier.classify(bitmap, .25f, .4f, .75f, .7f)) }
        finally { bitmap.recycle() }
    }

    @Test fun rejectsInvalidBoxesAndAmbiguousPixels() {
        val bitmap = frame(Color.GRAY)
        try {
            assertNull(TroopSideClassifier.classify(bitmap, .8f, .4f, .2f, .7f))
            assertNull(TroopSideClassifier.classify(bitmap, Float.NaN, .4f, .7f, .7f))
            assertNull(TroopSideClassifier.classify(bitmap, .25f, .4f, .75f, .7f))
        } finally { bitmap.recycle() }
    }
}
