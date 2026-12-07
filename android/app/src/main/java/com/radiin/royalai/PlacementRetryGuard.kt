package com.radiin.royalai

/** Bounded retries for cards that Android dispatched but the game did not consume. */
internal object PlacementRetryGuard {
    const val MAX_ATTEMPTS = 3

    fun shouldBlockRetry(
        card: String,
        slot: Int,
        blockedCard: String?,
        blockedSlot: Int,
        blockedUntilMs: Long,
        nowMs: Long,
        attempts: Int
    ): Boolean {
        if (card.isBlank() || slot !in 0..3) return true
        if (card != blockedCard || slot != blockedSlot) return false
        return attempts >= MAX_ATTEMPTS || nowMs < blockedUntilMs
    }

    fun nextAttempt(card: String, slot: Int, blockedCard: String?, blockedSlot: Int, attempts: Int): Int =
        if (card == blockedCard && slot == blockedSlot) attempts + 1 else 1

    fun shouldDispatch(
        card: String,
        slot: Int,
        blockedCard: String?,
        blockedSlot: Int,
        blockedSlotStillVisible: Boolean,
        blockedUntilMs: Long,
        nowMs: Long,
        attempts: Int
    ): Boolean {
        if (card.isBlank() || slot !in 0..3) return false
        val sameBlockedCard = card == blockedCard && slot == blockedSlot
        if (!sameBlockedCard || !blockedSlotStillVisible) return true
        return !shouldBlockRetry(
            card, slot, blockedCard, blockedSlot,
            blockedUntilMs, nowMs, attempts
        )
    }
}
