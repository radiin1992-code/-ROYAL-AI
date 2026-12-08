package com.radiin.royalai

enum class ArenaZone { OWN_BACK, OWN_MIDDLE, OWN_BRIDGE_APPROACH, RIVER, ENEMY_BRIDGE_APPROACH, ENEMY_MIDDLE, ENEMY_BACK, OUTSIDE }
enum class ArenaLane { LEFT, RIGHT, CENTER }

data class ArenaPosition(
    val x: Float,
    val y: Float,
    val zone: ArenaZone,
    val lane: ArenaLane,
    val onPlayableGround: Boolean
)

/**
 * Normalized coordinate interpretation for the standard landscape match view.
 * This is a geometry layer, not a visual map detector: frame calibration must
 * establish that the screenshot is correctly cropped/oriented before use.
 */
object ArenaMapGeometry {
    fun locate(x: Float, y: Float): ArenaPosition? {
        if (!x.isFinite() || !y.isFinite() || x !in 0f..1f || y !in 0f..1f) return null
        val lane = when {
            x < 0.39f -> ArenaLane.LEFT
            x > 0.61f -> ArenaLane.RIGHT
            else -> ArenaLane.CENTER
        }
        val zone = when {
            y < 0.08f || y > 0.92f -> ArenaZone.OUTSIDE
            y < 0.24f -> ArenaZone.ENEMY_BACK
            y < 0.39f -> ArenaZone.ENEMY_MIDDLE
            y < 0.46f -> ArenaZone.ENEMY_BRIDGE_APPROACH
            y <= 0.54f -> ArenaZone.RIVER
            y <= 0.61f -> ArenaZone.OWN_BRIDGE_APPROACH
            y <= 0.76f -> ArenaZone.OWN_MIDDLE
            else -> ArenaZone.OWN_BACK
        }
        val playable = zone != ArenaZone.OUTSIDE && zone != ArenaZone.RIVER &&
            lane != ArenaLane.CENTER
        return ArenaPosition(x, y, zone, lane, playable)
    }

    fun isLegalPlacement(x: Float, y: Float): Boolean {
        val position = locate(x, y) ?: return false
        // Opponent half and river are not legal placement targets for ordinary
        // troop cards; spell legality is a separate card-specific rule.
        return position.onPlayableGround &&
            position.zone in setOf(
                ArenaZone.OWN_BACK,
                ArenaZone.OWN_MIDDLE,
                ArenaZone.OWN_BRIDGE_APPROACH
            )
    }
}
