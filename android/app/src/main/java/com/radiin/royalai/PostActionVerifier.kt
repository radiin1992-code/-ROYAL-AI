package com.radiin.royalai

/** Evidence collected after Android dispatches a card gesture. */
data class PlacementEvidence(
    val gestureDispatched: Boolean,
    val selectedCardBeforeDrop: Boolean?,
    val expectedCard: String,
    val beforeHand: List<String?>,
    val afterHand: List<String?>,
    val observationAgeMs: Long
)

data class PlacementVerification(val status: Status, val reason: String) {
    enum class Status { CONFIRMED, REJECTED, UNKNOWN }
}

/**
 * Distinguishes Android gesture delivery from the game consuming a card.
 * A callback alone can never produce CONFIRMED.
 */
object PostActionVerifier {
    const val MAX_EVIDENCE_AGE_MS = 3_500L

    fun verify(evidence: PlacementEvidence): PlacementVerification {
        if (evidence.expectedCard.isBlank() || evidence.beforeHand.size != 4 ||
            evidence.afterHand.size != 4 || evidence.observationAgeMs < 0L)
            return PlacementVerification(PlacementVerification.Status.UNKNOWN, "invalid_evidence")
        if (evidence.expectedCard !in evidence.beforeHand)
            return PlacementVerification(PlacementVerification.Status.UNKNOWN, "expected_card_missing_from_before_hand")
        if (!evidence.gestureDispatched)
            return PlacementVerification(PlacementVerification.Status.REJECTED, "gesture_not_dispatched")
        if (evidence.observationAgeMs > MAX_EVIDENCE_AGE_MS)
            return PlacementVerification(PlacementVerification.Status.UNKNOWN, "stale_post_action_observation")
        if (evidence.selectedCardBeforeDrop == false)
            return PlacementVerification(PlacementVerification.Status.REJECTED, "card_selection_not_observed")

        val sameCardRemainsInSameSlot = evidence.beforeHand.indices.any { index ->
            evidence.beforeHand[index] == evidence.expectedCard &&
                evidence.afterHand[index] == evidence.expectedCard
        }
        val handChanged = evidence.beforeHand != evidence.afterHand
        if (evidence.selectedCardBeforeDrop == true && handChanged && !sameCardRemainsInSameSlot)
            return PlacementVerification(PlacementVerification.Status.CONFIRMED, "hand_transition_after_selected_card_gesture")
        if (evidence.selectedCardBeforeDrop == null || !handChanged)
            return PlacementVerification(PlacementVerification.Status.UNKNOWN, "game_acceptance_not_proven")
        return PlacementVerification(PlacementVerification.Status.REJECTED, "expected_card_not_consumed")
    }
}
