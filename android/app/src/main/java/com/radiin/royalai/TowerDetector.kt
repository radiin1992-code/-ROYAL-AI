package com.radiin.royalai

data class DetectedTowerBox(
    val name: String, val confidence: Float,
    val left: Float, val top: Float, val right: Float, val bottom: Float
) {
    val centerX: Float get() = (left + right) / 2f
    val centerY: Float get() = (top + bottom) / 2f
}

data class TowerObservation(
    val name: String,
    val type: String,
    val side: String?,
    val x: Float,
    val y: Float,
    val confidence: Float
)

/** Semantic tower detection and normalization, independent from model inference. */
object TowerDetector {
    fun detect(boxes: List<DetectedTowerBox>): List<TowerObservation> =
        boxes.filter { box ->
            box.centerY in 0.08f..0.92f && box.centerX.isFinite() &&
                box.confidence.isFinite() && box.confidence in 0f..1f &&
                box.right > box.left && box.bottom > box.top
        }.map { box ->
            val key = box.name.trim().lowercase()
            val side = when {
                key.startsWith("ally_") || key.startsWith("blue_") -> "blue"
                key.startsWith("enemy_") || key.startsWith("red_") -> "red"
                else -> null
            }
            val type = when {
                key.contains("king") -> "king"
                key.contains("princess") -> "princess"
                else -> "unknown"
            }
            TowerObservation(key, type, side, box.centerX, box.centerY, box.confidence)
        }
}
