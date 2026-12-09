package com.radiin.royalai

import kotlin.math.max
import kotlin.math.min

data class VisionDetection(
    val name: String,
    val confidence: Float,
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float
) {
    val cx: Float get() = (left + right) / 2f
    val cy: Float get() = (top + bottom) / 2f
}

/**
 * Decodes YOLOv5/v8/v11-style float output tensors into normalized boxes.
 * Handles feature-first and anchor-first output layouts, optional objectness,
 * letterbox reversal, confidence filtering, bounded candidate count and class-
 * aware NMS. It contains no Android or TensorFlow dependencies.
 */
object YoloOutputDecoder {
    fun decode(
        raw: Array<Array<FloatArray>>,
        outputShape: IntArray,
        classNames: List<String>,
        confidenceThreshold: Float,
        frameWidth: Int,
        frameHeight: Int,
        inputWidth: Int,
        inputHeight: Int,
        scale: Float,
        padX: Float,
        padY: Float,
        maxCandidates: Int = 400,
        maxResults: Int = 80,
        nmsIou: Float = 0.48f
    ): List<VisionDetection> {
        require(outputShape.size == 3 && outputShape[0] == 1) { "YOLO output must be batch-one rank three" }
        require(raw.size == 1 && raw[0].size == outputShape[1]) { "Raw output shape mismatch" }
        require(outputShape[2] > 0 && raw[0].all { it.size == outputShape[2] }) { "Raw output tensor is ragged" }
        require(classNames.isNotEmpty() && classNames.none { it.isBlank() }) { "Class labels are empty" }
        require(confidenceThreshold.isFinite() && confidenceThreshold in 0f..1f)
        require(frameWidth > 0 && frameHeight > 0 && inputWidth > 0 && inputHeight > 0)
        require(scale.isFinite() && scale > 0f && padX.isFinite() && padY.isFinite())
        require(maxCandidates > 0 && maxResults > 0 && nmsIou in 0f..1f)

        val a = outputShape[1]
        val b = outputShape[2]
        val featureFirst = a == 4 + classNames.size || a == 5 + classNames.size
        val featureCount = if (featureFirst) a else b
        val anchors = if (featureFirst) b else a
        require(featureCount == 4 + classNames.size || featureCount == 5 + classNames.size) {
            "YOLO feature count does not match class labels"
        }
        val hasObjectness = featureCount == 5 + classNames.size
        val candidates = ArrayList<VisionDetection>()
        for (i in 0 until anchors) {
            fun value(feature: Int): Float =
                if (featureFirst) raw[0][feature][i] else raw[0][i][feature]
            val cx = value(0)
            val cy = value(1)
            val bw = value(2)
            val bh = value(3)
            val objectness = if (hasObjectness) value(4) else 1f
            if (listOf(cx, cy, bw, bh, objectness).any { !it.isFinite() } ||
                bw <= 0f || bh <= 0f || objectness !in 0f..1f) continue
            val classOffset = if (hasObjectness) 5 else 4
            var bestIndex = -1
            var bestScore = 0f
            for (c in classNames.indices) {
                val score = value(classOffset + c) * objectness
                if (score.isFinite() && score > bestScore) {
                    bestScore = score
                    bestIndex = c
                }
            }
            if (bestIndex < 0 || bestScore < confidenceThreshold) continue
            val left = ((cx - bw / 2f) - padX) / scale / frameWidth
            val top = ((cy - bh / 2f) - padY) / scale / frameHeight
            val right = ((cx + bw / 2f) - padX) / scale / frameWidth
            val bottom = ((cy + bh / 2f) - padY) / scale / frameHeight
            if (listOf(left, top, right, bottom).any { !it.isFinite() }) continue
            val box = VisionDetection(
                classNames[bestIndex], bestScore,
                left.coerceIn(0f, 1f), top.coerceIn(0f, 1f),
                right.coerceIn(0f, 1f), bottom.coerceIn(0f, 1f)
            )
            if (box.right > box.left && box.bottom > box.top) candidates.add(box)
        }
        val bounded = candidates.sortedByDescending { it.confidence }.take(maxCandidates)
        val kept = ArrayList<VisionDetection>()
        for (item in bounded) {
            if (kept.none { it.name == item.name && intersectionOverUnion(it, item) > nmsIou }) {
                kept.add(item)
                if (kept.size >= maxResults) break
            }
        }
        return kept
    }

    private fun intersectionOverUnion(a: VisionDetection, b: VisionDetection): Float {
        val width = max(0f, min(a.right, b.right) - max(a.left, b.left))
        val height = max(0f, min(a.bottom, b.bottom) - max(a.top, b.top))
        val intersection = width * height
        val union = (a.right - a.left) * (a.bottom - a.top) +
            (b.right - b.left) * (b.bottom - b.top) - intersection
        return if (union <= 0f) 0f else intersection / union
    }
}
