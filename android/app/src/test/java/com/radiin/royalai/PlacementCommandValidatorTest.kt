package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PlacementCommandValidatorTest {
    private val now = 10_000L

    @Test fun acceptsFreshCardAndNormalizedArenaTarget() {
        val result = PlacementCommandValidator.validate("knight", 2, 0.5, 0.6, now + 1000, now)
        assertTrue(result.accepted)
        assertEquals("knight", result.command?.card)
        assertEquals(2, result.command?.slot)
    }

    @Test fun rejectsUnknownCardOrInvalidSlot() {
        assertEquals("empty_card", PlacementCommandValidator.validate("", 0, .5, .5, now + 1, now).reason)
        assertEquals("invalid_hand_slot", PlacementCommandValidator.validate("knight", 4, .5, .5, now + 1, now).reason)
    }

    @Test fun rejectsNonFiniteAndOutOfArenaCoordinates() {
        assertEquals("non_finite_coordinates", PlacementCommandValidator.validate("knight", 0, Double.NaN, .5, now + 1, now).reason)
        assertEquals("target_outside_safe_arena", PlacementCommandValidator.validate("knight", 0, .01, .5, now + 1, now).reason)
        assertEquals("target_outside_safe_arena", PlacementCommandValidator.validate("knight", 0, .5, .9, now + 1, now).reason)
    }

    @Test fun rejectsExpiredOrOverlongCommands() {
        assertEquals("command_expired", PlacementCommandValidator.validate("knight", 0, .5, .5, now, now).reason)
        assertEquals("command_expiry_too_far", PlacementCommandValidator.validate("knight", 0, .5, .5, now + 5001, now).reason)
    }

    @Test fun neverReturnsCommandWhenRejected() {
        val result = PlacementCommandValidator.validate("knight", -1, .5, .5, now + 1, now)
        assertFalse(result.accepted)
        assertEquals(null, result.command)
    }
}
