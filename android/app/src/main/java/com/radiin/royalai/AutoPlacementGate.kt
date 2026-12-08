package com.radiin.royalai

/** Conservative multi-signal gate for any optional in-game drag. */
object AutoPlacementGate {
    data class Evidence(
        val gameForeground: Boolean,
        val commandFresh: Boolean,
        val card: String,
        val handCard: String,
        val slotConfidence: Float,
        val elixir: Int?,
        val timerSeconds: Int?,
        val visionConfidence: Float,
        val towerConfidence: Float,
        val towerCount: Int,
        val frameWidth: Int,
        val frameHeight: Int,
        val slot: Int,
        val x: Float,
        val y: Float,
        val stableFrames: Int
    )

    data class Verdict(val allowed: Boolean, val checks: List<String>) {
        val summary: String get() = checks.joinToString(" • ")
    }

    fun evaluate(e: Evidence): Verdict {
        val checks = mutableListOf<String>()
        fun check(ok: Boolean, label: String) {
            checks += if (ok) "✓ $label" else "✕ $label"
        }
        check(e.gameForeground, "game foreground")
        check(e.commandFresh, "fresh strategy command")
        check(e.card.isNotBlank() && e.card.equals(e.handCard, ignoreCase = true) && e.slot in 0..3,
            "card identity and slot match")
        check(e.slotConfidence.isFinite() && e.slotConfidence >= 0.82f, "hand confidence ≥ 0.82")
        check(e.elixir != null && e.elixir in 1..10, "elixir readable")
        check(e.timerSeconds != null && e.timerSeconds in 1..300, "match clock readable")
        check(e.visionConfidence.isFinite() && e.visionConfidence >= 0.60f, "arena vision confidence ≥ 0.60")
        check(e.towerCount > 0 && e.towerConfidence.isFinite() && e.towerConfidence >= 0.55f,
            "tower evidence present")
        check(ScreenGeometry.isValidFrame(e.frameWidth, e.frameHeight), "frame geometry valid")
        check(e.x.isFinite() && e.y.isFinite() &&
            ScreenGeometry.arenaTarget(e.frameWidth, e.frameHeight, e.x, e.y) != null,
            "target coordinates valid")
        check(e.stableFrames >= 2, "same recommendation in 2 frames")
        return Verdict(checks.all { it.startsWith("✓") }, checks)
    }
}
