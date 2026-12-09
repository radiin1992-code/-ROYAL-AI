package com.radiin.royalai

/**
 * Pure validation boundary between strategy output and Android touch input.
 * Coordinates are normalized against the exact captured landscape frame.
 */
data class ValidatedPlacementCommand(
    val card: String,
    val slot: Int,
    val x: Float,
    val y: Float,
    val expiresAtMs: Long
)

data class PlacementValidationResult(
    val command: ValidatedPlacementCommand?,
    val reason: String
) {
    val accepted: Boolean get() = command != null
}

object PlacementCommandValidator {
    private const val MIN_X = 0.03
    private const val MAX_X = 0.97
    private const val MIN_Y = 0.12
    private const val MAX_Y = 0.82
    private const val MAX_FUTURE_MS = 5_000L

    fun validate(
        card: String,
        slot: Int,
        x: Double,
        y: Double,
        expiresAtMs: Long,
        nowMs: Long
    ): PlacementValidationResult {
        if (card.isBlank()) return PlacementValidationResult(null, "empty_card")
        if (slot !in 0..3) return PlacementValidationResult(null, "invalid_hand_slot")
        if (!x.isFinite() || !y.isFinite()) return PlacementValidationResult(null, "non_finite_coordinates")
        if (x !in MIN_X..MAX_X || y !in MIN_Y..MAX_Y) {
            return PlacementValidationResult(null, "target_outside_safe_arena")
        }
        if (expiresAtMs <= nowMs) return PlacementValidationResult(null, "command_expired")
        if (expiresAtMs > nowMs + MAX_FUTURE_MS) {
            return PlacementValidationResult(null, "command_expiry_too_far")
        }
        return PlacementValidationResult(
            ValidatedPlacementCommand(card, slot, x.toFloat(), y.toFloat(), expiresAtMs),
            "accepted"
        )
    }
}
