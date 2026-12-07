package com.radiin.royalai

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PlacementRetryGuardTest {
    @Test
    fun blocksSameCardAndSlotEvenAfterCooldownDeadline() {
        assertTrue(
            PlacementRetryGuard.isCoolingDown(
                "knight", 1, "knight", 1, 5000L, 5000L
            )
        )
        assertTrue(
            PlacementRetryGuard.isCoolingDown(
                "knight", 1, "knight", 1, 5000L, 90000L
            )
        )
    }

    @Test
    fun differentCardOrSlotCanProceed() {
        assertFalse(
            PlacementRetryGuard.isCoolingDown(
                "archers", 1, "knight", 1, 5000L, 1000L
            )
        )
        assertFalse(
            PlacementRetryGuard.isCoolingDown(
                "knight", 2, "knight", 1, 5000L, 1000L
            )
        )
    }

    @Test
    fun invalidCommandIsRejected() {
        assertTrue(
            PlacementRetryGuard.isCoolingDown(
                "", 1, null, -1, 0L, 1000L
            )
        )
        assertTrue(
            PlacementRetryGuard.isCoolingDown(
                "knight", 4, null, -1, 0L, 1000L
            )
        )
    }
}
