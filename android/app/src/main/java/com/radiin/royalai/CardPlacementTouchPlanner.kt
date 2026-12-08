package com.radiin.royalai

/**
 * Converts a validated card command into screen-space tap points.
 * This class does not dispatch gestures; Android Accessibility owns dispatch
 * and must verify card selection before the second tap.
 */
data class CardTouchPlan(
    val card: String,
    val slot: Int,
    val selectX: Float,
    val selectY: Float,
    val placeX: Float,
    val placeY: Float
)

object CardPlacementTouchPlanner {
    fun create(
        command: ValidatedPlacementCommand,
        screenshotWidth: Int,
        screenshotHeight: Int
    ): CardTouchPlan? {
        if (!ScreenGeometry.isValidLandscape(screenshotWidth, screenshotHeight)) return null
        val select = ScreenGeometry.cardCenter(screenshotWidth, screenshotHeight, command.slot) ?: return null
        val place = ScreenGeometry.arenaTarget(
            screenshotWidth, screenshotHeight, command.x, command.y
        ) ?: return null
        if (!select.x.isFinite() || !select.y.isFinite() ||
            !place.x.isFinite() || !place.y.isFinite()) return null
        return CardTouchPlan(
            card = command.card,
            slot = command.slot,
            selectX = select.x,
            selectY = select.y,
            placeX = place.x,
            placeY = place.y
        )
    }
}
