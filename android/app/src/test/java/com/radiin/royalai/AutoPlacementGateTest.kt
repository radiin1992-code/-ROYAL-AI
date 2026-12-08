package com.radiin.royalai

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AutoPlacementGateTest {
    private fun evidence(
        elixir: Int? = 7,
        stableFrames: Int = 2,
        handConfidence: Float = 0.94f,
        towerCount: Int = 2,
        gameForeground: Boolean = true
    ) = AutoPlacementGate.Evidence(
        gameForeground = gameForeground,
        commandFresh = true,
        card = "knight",
        handCard = "knight",
        slotConfidence = handConfidence,
        elixir = elixir,
        timerSeconds = 120,
        visionConfidence = 0.82f,
        towerConfidence = 0.76f,
        towerCount = towerCount,
        frameWidth = 1280,
        frameHeight = 720,
        slot = 0,
        x = 0.50f,
        y = 0.65f,
        stableFrames = stableFrames
    )

    @Test fun allowsOnlyWhenEveryIndependentSignalPasses() {
        assertTrue(AutoPlacementGate.evaluate(evidence()).allowed)
    }

    @Test fun blocksUnreadableElixir() {
        assertFalse(AutoPlacementGate.evaluate(evidence(elixir = null)).allowed)
    }

    @Test fun blocksUnstableRecommendation() {
        assertFalse(AutoPlacementGate.evaluate(evidence(stableFrames = 1)).allowed)
    }

    @Test fun blocksWeakHandRecognition() {
        assertFalse(AutoPlacementGate.evaluate(evidence(handConfidence = 0.60f)).allowed)
    }

    @Test fun blocksMissingTowerEvidence() {
        assertFalse(AutoPlacementGate.evaluate(evidence(towerCount = 0)).allowed)
    }

    @Test fun blocksWhenGameIsNotForeground() {
        assertFalse(AutoPlacementGate.evaluate(evidence(gameForeground = false)).allowed)
    }
}
