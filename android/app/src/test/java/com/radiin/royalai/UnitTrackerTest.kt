package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class UnitTrackerTest {
    @Test fun preservesIdForNearbySameTeamSameUnit() {
        val tracker = UnitTracker()
        val first = tracker.update(listOf(UnitObservation("knight", "blue", .2f, .6f, .9f)), 1000).single()
        val next = tracker.update(listOf(UnitObservation("knight", "blue", .22f, .61f, .92f)), 1100).single()
        assertEquals(first.trackId, next.trackId)
    }

    @Test fun doesNotMergeDifferentTeamsOrUnitTypes() {
        val tracker = UnitTracker()
        val first = tracker.update(listOf(UnitObservation("knight", "blue", .2f, .6f, .9f)), 1000).single()
        val enemy = tracker.update(listOf(UnitObservation("knight", "red", .2f, .6f, .9f)), 1100).single()
        val other = tracker.update(listOf(UnitObservation("archers", "blue", .2f, .6f, .9f)), 1200).single()
        assertNotEquals(first.trackId, enemy.trackId)
        assertNotEquals(first.trackId, other.trackId)
    }

    @Test fun expiresOldTracksAndResetsIds() {
        val tracker = UnitTracker(maxAgeMs = 100)
        val first = tracker.update(listOf(UnitObservation("knight", "blue", .2f, .6f, .9f)), 1000).single()
        val expired = tracker.update(listOf(UnitObservation("knight", "blue", .2f, .6f, .9f)), 1200).single()
        assertNotEquals(first.trackId, expired.trackId)
        tracker.reset()
        assertEquals(1L, tracker.update(listOf(UnitObservation("knight", "blue", .2f, .6f, .9f)), 1300).single().trackId)
    }
}
