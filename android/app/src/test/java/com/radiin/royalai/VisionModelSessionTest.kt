package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class VisionModelSessionTest {
    @Test fun acceptsUniqueNonBlankLabelSetsAtRequiredSize() {
        val labels = (0 until 100).map { "card_$it" }
        VisionModelSession.validateLabels(labels, 100, "hand")
        assertEquals(100, labels.size)
    }

    @Test fun rejectsTooFewLabels() {
        assertThrows(IllegalArgumentException::class.java) {
            VisionModelSession.validateLabels(listOf("knight"), 2, "troop")
        }
    }

    @Test fun rejectsBlankAndDuplicateLabels() {
        assertThrows(IllegalArgumentException::class.java) {
            VisionModelSession.validateLabels(listOf("knight", " "), 2, "troop")
        }
        assertThrows(IllegalArgumentException::class.java) {
            VisionModelSession.validateLabels(listOf("Knight", "knight"), 2, "troop")
        }
    }
}
