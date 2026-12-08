package com.radiin.royalai

data class DetectedUnitBox(
    val name: String, val confidence: Float,
    val left: Float, val top: Float, val right: Float, val bottom: Float
) {
    val centerX: Float get() = (left + right) / 2f
    val centerY: Float get() = (top + bottom) / 2f
}

/**
 * Semantic unit-detection stage. The injected raw detector is responsible for
 * model inference; this component filters arena bounds, resolves team ownership,
 * normalizes names, and emits tactical observations.
 */
class UnitDetector {
    fun detect(
        boxes: List<DetectedUnitBox>,
        normalizeName: (String) -> String,
        classifySide: (DetectedUnitBox) -> String?
    ): List<UnitObservation> = boxes.mapNotNull { box ->
        if (box.centerY !in 0.08f..0.82f || !box.centerX.isFinite() ||
            !box.centerY.isFinite() || !box.confidence.isFinite() ||
            box.confidence !in 0f..1f) return@mapNotNull null
        val raw = box.name.lowercase()
        val side = when {
            raw.startsWith("ally_") -> "blue"
            raw.startsWith("enemy_") -> "red"
            else -> classifySide(box) ?: return@mapNotNull null
        }
        val name = normalizeName(raw)
        if (name.isBlank()) return@mapNotNull null
        UnitObservation(name, side, box.centerX, box.centerY, box.confidence)
    }
}
