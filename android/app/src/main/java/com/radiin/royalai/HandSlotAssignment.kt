package com.radiin.royalai

/** Assigns each visual card detection to at most one hand slot. */
object HandSlotAssignment {
    data class Candidate(
        val x: Float,
        val card: String,
        val confidence: Float
    )

    fun assign(
        candidates: List<Candidate>,
        slotCenters: List<Float>,
        tolerance: Float
    ): List<Candidate?> {
        require(tolerance.isFinite() && tolerance > 0f)
        require(slotCenters.all { it.isFinite() && it in 0f..1f })
        val result = MutableList<Candidate?>(slotCenters.size) { null }
        val used = HashSet<Int>()

        // Reserve detections in confidence order; one detection can never
        // populate two adjacent slots when their tolerance windows overlap.
        for (index in candidates.indices.sortedByDescending {
            candidates[it].confidence
        }) {
            val candidate = candidates[index]
            if (!candidate.x.isFinite() || candidate.x !in 0f..1f ||
                !candidate.confidence.isFinite() || candidate.confidence !in 0f..1f ||
                candidate.card.isBlank()) continue

            val slot = slotCenters.indices
                .filter { result[it] == null &&
                    kotlin.math.abs(candidate.x - slotCenters[it]) <= tolerance }
                .minByOrNull { kotlin.math.abs(candidate.x - slotCenters[it]) }
                ?: continue
            if (used.add(index)) result[slot] = candidate
        }
        return result
    }
}
