package com.radiin.royalai

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PlacementRetryGuardTest {
    @Test
    fun blocksSameCardAndSlotUntilTheVisibleSlotChanges() {
        assertTrue(
            PlacementRetryGuard.blocksSameUnconsumedCard(
                "knight", 1, "knight", 1
            )
        )
    }

    @Test
    fun allowsDifferentCardOrDifferentSlot() {
        assertFalse(
            PlacementRetryGuard.blocksSameUnconsumedCard(
                "archers", 1, "knight", 1
            )
        )
        assertFalse(
            PlacementRetryGuard.blocksSameUnconsumedCard(
                "knight", 2, "knight", 1
            )
        )
    }

    @Test
    fun rejectsInvalidCardOrSlot() {
        assertTrue(
            PlacementRetryGuard.blocksSameUnconsumedCard(
                "", 1, null, -1
            )
        )
        assertTrue(
            PlacementRetryGuard.blocksSameUnconsumedCard(
                "knight", 4, null, -1
            )
        )
    }
}
