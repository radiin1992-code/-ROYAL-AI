package com.radiin.royalai

import android.graphics.Bitmap
import kotlin.math.abs

data class HandCardDetection(val name: String, val confidence: Float, val centerX: Float, val centerY: Float)
data class HandCardRecognition(val card: String?, val confidence: Float)

/**
 * Extracts the bottom hand crop, maps model detections to the four fixed card
 * slots, and leaves uncertain slots empty. Model inference and label canonicalization
 * are injected so slot logic can be tested independently from TensorFlow Lite.
 */
class HandCardRecognizer(
    private val cropTopRatio: Float = 0.755f,
    private val slotCenters: List<Float> = listOf(0.311f, 0.498f, 0.687f, 0.875f),
    private val maxSlotDistance: Float = 0.105f
) {
    fun recognize(
        frame: Bitmap,
        detect: (Bitmap) -> List<HandCardDetection>,
        canonicalize: (String) -> String
    ): List<HandCardRecognition> {
        if (frame.isRecycled || frame.width <= 0 || frame.height <= 0 ||
            frame.width <= frame.height || cropTopRatio !in 0f..0.95f) {
            return List(4) { HandCardRecognition(null, 0f) }
        }
        val top = (frame.height * cropTopRatio).toInt().coerceIn(0, frame.height - 1)
        val crop = Bitmap.createBitmap(frame, 0, top, frame.width, frame.height - top)
        val detections = try { detect(crop) } finally { crop.recycle() }
        return assignDetections(detections, canonicalize)
    }

    /** Pure four-slot assignment API for deterministic tests and alternate frame sources. */
    fun assignDetections(
        detections: List<HandCardDetection>,
        canonicalize: (String) -> String
    ): List<HandCardRecognition> {
        val candidates = detections.mapNotNull { detection ->
            if (detection.centerY !in 0.10f..0.95f || !detection.centerX.isFinite() ||
                !detection.confidence.isFinite() || detection.confidence !in 0f..1f) {
                return@mapNotNull null
            }
            val canonicalCard = canonicalize(detection.name).trim()
            // Non-playable detector classes (for example "mystery-card") must
            // never occupy a hand slot or become a placement candidate.
            if (canonicalCard.isEmpty()) return@mapNotNull null
            HandSlotAssignment.Candidate(
                x = detection.centerX,
                card = canonicalCard,
                confidence = detection.confidence
            )
        }
        return HandSlotAssignment.assign(candidates, slotCenters, maxSlotDistance)
            .map { HandCardRecognition(it?.card, it?.confidence ?: 0f) }
    }
}
