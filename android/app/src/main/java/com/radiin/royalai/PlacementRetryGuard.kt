package com.radiin.royalai

/** Bounded retry guard for a card whose previous placement was not confirmed. */
internal object PlacementRetryGuard {
    fun isCoolingDown(
        card: String,
        slot: Int,
        blockedCard: String?,
        blockedSlot: Int,
        blockedUntilMs: Long,
        nowMs: Long
    ): Boolean {
        if (card.isBlank() || slot !in 0..3) return true
        return card == blockedCard && slot == blockedSlot && nowMs < blockedUntilMs
    }
}
