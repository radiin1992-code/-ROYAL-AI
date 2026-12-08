package com.radiin.royalai

import org.junit.Assert.assertTrue
import org.junit.Test

class PlacementTelemetryTest {
    @Test fun recordsAllFourStagesSeparately() {
        PlacementTelemetry.resetForTest()
        PlacementTelemetry.record(PlacementTelemetry.Stage.CARD_TAP_SENT)
        PlacementTelemetry.record(PlacementTelemetry.Stage.CARD_SELECTED)
        PlacementTelemetry.record(PlacementTelemetry.Stage.ARENA_TAP_SENT)
        PlacementTelemetry.record(PlacementTelemetry.Stage.CARD_PLAY_CONFIRMED)
        val snapshot = PlacementTelemetry.snapshot()
        assertTrue(snapshot.contains("CARD_TAP_SENT=1"))
        assertTrue(snapshot.contains("CARD_SELECTED=1"))
        assertTrue(snapshot.contains("ARENA_TAP_SENT=1"))
        assertTrue(snapshot.contains("CARD_PLAY_CONFIRMED=1"))
        assertTrue(snapshot.contains("last=CARD_PLAY_CONFIRMED"))
    }
    @Test fun missingOrEmptySlotNeverClaimsCardWasPlayed() {
        assertTrue(!PlacementTelemetry.confirmsCardConsumed(false, null, "knight"))
        assertTrue(!PlacementTelemetry.confirmsCardConsumed(true, null, "knight"))
        assertTrue(!PlacementTelemetry.confirmsCardConsumed(true, "", "knight"))
        assertTrue(!PlacementTelemetry.confirmsCardConsumed(true, "knight", "knight"))
    }

    @Test fun replacementCardConfirmsConsumption() {
        assertTrue(PlacementTelemetry.confirmsCardConsumed(true, "archers", "knight"))
    }

}
