package com.radiin.royalai

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PlacementRetryGuardTest {
    @Test
    fun blocksSameCardDuringCooldown() {
        assertTrue(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 1, "knight", 1, 2400L, 1200L, 1
            )
        )
    }

    @Test
    fun allowsSameCardAfterCooldownWhileRetryBudgetRemains() {
        assertFalse(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 1, "knight", 1, 2400L, 2400L, 1
            )
        )
        assertFalse(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 1, "knight", 1, 2400L, 9000L, 2
            )
        )
    }

    @Test
    fun stopsRetryingAfterMaximumAttemptsUntilHandSlotChanges() {
        assertTrue(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 1, "knight", 1, 0L, 9000L,
                PlacementRetryGuard.MAX_ATTEMPTS
            )
        )
    }

    @Test
    fun differentCardOrSlotCanProceedImmediately() {
        assertFalse(
            PlacementRetryGuard.shouldBlockRetry(
                "archers", 1, "knight", 1, 2400L, 1000L, 1
            )
        )
        assertFalse(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 2, "knight", 1, 2400L, 1000L, 1
            )
        )
    }

    @Test
    fun invalidCardOrSlotIsRejected() {
        assertTrue(
            PlacementRetryGuard.shouldBlockRetry(
                "", 1, null, -1, 0L, 1000L, 0
            )
        )
        assertTrue(
            PlacementRetryGuard.shouldBlockRetry(
                "knight", 4, null, -1, 0L, 1000L, 0
            )
        )
    }

    @Test
    fun nextAttemptResetsForANewSlotAndIncrementsForSameSlot() {
        assertEquals(2, PlacementRetryGuard.nextAttempt("knight", 1, "knight", 1, 1))
        assertEquals(1, PlacementRetryGuard.nextAttempt("archers", 2, "knight", 1, 2))
    }

    @Test
    fun dispatchesSameCardAfterCooldownWhenRetryBudgetRemains() {
        assertTrue(
            PlacementRetryGuard.shouldDispatch(
                "knight", 1, "knight", 1, true, 2400L, 2400L, 1
            )
        )
    }

    @Test
    fun blocksSameCardDuringCooldownAndAfterRetryBudget() {
        assertFalse(
            PlacementRetryGuard.shouldDispatch(
                "knight", 1, "knight", 1, true, 2400L, 1200L, 1
            )
        )
        assertFalse(
            PlacementRetryGuard.shouldDispatch(
                "knight", 1, "knight", 1, true, 0L, 9000L,
                PlacementRetryGuard.MAX_ATTEMPTS
            )
        )
    }

    @Test
    fun dispatchesDifferentCardAndReusedSlotWhenVisibleCardChanged() {
        assertTrue(
            PlacementRetryGuard.shouldDispatch(
                "archers", 1, "knight", 1, true, 2400L, 1000L, 1
            )
        )
        assertTrue(
            PlacementRetryGuard.shouldDispatch(
                "knight", 1, "knight", 1, false, 2400L, 1000L, 1
            )
        )
    }

    private fun assertEquals(expected: Int, actual: Int) {
        org.junit.Assert.assertEquals(expected, actual)
    }
}
