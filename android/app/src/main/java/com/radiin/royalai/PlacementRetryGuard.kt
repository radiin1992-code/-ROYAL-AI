package com.radiin.royalai

/** Blocks repeating a card drag until the visible hand slot changes. */
internal object PlacementRetryGuard {
    fun isCoolingDown(
        card: String,
        slot: Int,
        blockedCard: String?,
        blockedSlot: Int,
        @Suppress("UNUSED_PARAMETER") blockedUntilMs: Long,
        @Suppress("UNUSED_PARAMETER") nowMs: Long
    ): Boolean {
        if (card.isBlank() || slot !in 0..3) return true
        return card == blockedCard && slot == blockedSlot
    }
}
