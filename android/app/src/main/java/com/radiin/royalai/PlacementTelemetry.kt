package com.radiin.royalai

/** Explicit evidence trail for each card-placement stage. */
internal object PlacementTelemetry {
    enum class Stage { CARD_TAP_SENT, CARD_SELECTED, ARENA_TAP_SENT, CARD_PLAY_CONFIRMED }

    @Volatile private var cardTapSent = 0
    @Volatile private var cardSelected = 0
    @Volatile private var arenaTapSent = 0
    @Volatile private var cardPlayConfirmed = 0
    @Volatile private var lastStage = "none"

    @Synchronized fun record(stage: Stage) {
        when (stage) {
            Stage.CARD_TAP_SENT -> cardTapSent++
            Stage.CARD_SELECTED -> cardSelected++
            Stage.ARENA_TAP_SENT -> arenaTapSent++
            Stage.CARD_PLAY_CONFIRMED -> cardPlayConfirmed++
        }
        lastStage = stage.name
    }

    /** Only a positively recognized replacement in the same slot proves consumption. */
    fun confirmsCardConsumed(slotObserved: Boolean, currentCard: String?, expectedCard: String): Boolean =
        slotObserved && !currentCard.isNullOrBlank() && currentCard != expectedCard

    @Synchronized fun snapshot(): String =
        "CARD_TAP_SENT=$cardTapSent | CARD_SELECTED=$cardSelected | ARENA_TAP_SENT=$arenaTapSent | CARD_PLAY_CONFIRMED=$cardPlayConfirmed | last=$lastStage"

    @Synchronized fun resetForTest() {
        cardTapSent = 0
        cardSelected = 0
        arenaTapSent = 0
        cardPlayConfirmed = 0
        lastStage = "none"
    }
}
