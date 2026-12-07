package com.radiin.royalai

/**
 * A dispatched gesture is not proof that the game consumed a card.
 * Keep the same card/slot blocked until a fresh screenshot shows that slot changed.
 */
internal object PlacementRetryGuard {
    fun blocksSameUnconsumedCard(
        card: String,
        slot: Int,
        blockedCard: String?,
        blockedSlot: Int
    ): Boolean {
        if (card.isBlank() || slot !in 0..3) return true
        return card == blockedCard && slot == blockedSlot
    }
}
