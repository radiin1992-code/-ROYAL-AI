package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Test

class YoloImagePreprocessorTest {
    @Test fun computesHorizontalPaddingForPortraitFrame() {
        val result = YoloImagePreprocessor().geometry(500, 1000, 640, 640)
        assertEquals(.64f, result.scale, .001f)
        assertEquals(160f, result.padX, .01f)
        assertEquals(0f, result.padY, .01f)
    }

    @Test fun computesVerticalPaddingForLandscapeFrame() {
        val result = YoloImagePreprocessor().geometry(1000, 500, 640, 640)
        assertEquals(.64f, result.scale, .001f)
        assertEquals(0f, result.padX, .01f)
        assertEquals(160f, result.padY, .01f)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInvalidGeometry() {
        YoloImagePreprocessor().geometry(0, 500, 640, 640)
    }
}
