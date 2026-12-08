package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Test

class PostActionVerifierTest {
    private val before = listOf("knight", "archers", "fireball", "giant")
    private val after = listOf("archers", "fireball", "giant", "minions")

    @Test fun confirmsOnlyWhenSelectionAndHandTransitionAreBothObserved() {
        val result = PostActionVerifier.verify(PlacementEvidence(true, true, "knight", before, after, 100))
        assertEquals(PlacementVerification.Status.CONFIRMED, result.status)
    }

    @Test fun androidDispatchAloneIsNeverSuccess() {
        val result = PostActionVerifier.verify(PlacementEvidence(true, null, "knight", before, before, 100))
        assertEquals(PlacementVerification.Status.UNKNOWN, result.status)
    }

    @Test fun rejectsWhenCardWasNotSelectedOrGestureWasNotDispatched() {
        assertEquals(PlacementVerification.Status.REJECTED,
            PostActionVerifier.verify(PlacementEvidence(false, true, "knight", before, after, 100)).status)
        assertEquals(PlacementVerification.Status.REJECTED,
            PostActionVerifier.verify(PlacementEvidence(true, false, "knight", before, before, 100)).status)
    }

    @Test fun staleAndMalformedEvidenceCannotConfirm() {
        assertEquals(PlacementVerification.Status.UNKNOWN,
            PostActionVerifier.verify(PlacementEvidence(true, true, "knight", before, after, 3501)).status)
        assertEquals(PlacementVerification.Status.UNKNOWN,
            PostActionVerifier.verify(PlacementEvidence(true, true, "knight", before.dropLast(1), after, 100)).status)
    }

    @Test fun cannotConfirmWhenExpectedCardWasNotInTheOriginalHand() {
        val result = PostActionVerifier.verify(PlacementEvidence(true, true, "not-in-hand", before, after, 100))
        assertEquals(PlacementVerification.Status.UNKNOWN, result.status)
    }

    @Test fun unchangedHandCannotConfirm() {
        assertEquals(PlacementVerification.Status.UNKNOWN,
            PostActionVerifier.verify(PlacementEvidence(true, true, "knight", before, before, 100)).status)
    }
}
