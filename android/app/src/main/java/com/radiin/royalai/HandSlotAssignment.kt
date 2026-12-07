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
        val usedCards = HashSet<String>()

        // Lock the least ambiguous detections first. A detection centered
        // on slot 2 must not steal slot 2 from a stronger exact-center match
        // merely because its confidence is slightly higher.
        val ordered = candidates.indices.sortedWith(
            compareBy<Int> { index ->
                val x = candidates[index].x
                if (!x.isFinite()) Float.POSITIVE_INFINITY
                else slotCenters.minOfOrNull { center ->
                    kotlin.math.abs(x - center)
                } ?: Float.POSITIVE_INFINITY
            }.thenByDescending { index ->
                val confidence = candidates[index].confidence
                if (confidence.isFinite()) confidence else Float.NEGATIVE_INFINITY
            }
        )
        for (index in ordered) {
            val candidate = candidates[index]
            if (!candidate.x.isFinite() || candidate.x !in 0f..1f ||
                !candidate.confidence.isFinite() || candidate.confidence !in 0f..1f ||
                candidate.card.isBlank()) continue

            val slot = slotCenters.indices
                .filter { result[it] == null &&
                    kotlin.math.abs(candidate.x - slotCenters[it]) <= tolerance }
                .minByOrNull { kotlin.math.abs(candidate.x - slotCenters[it]) }
                ?: continue
            if (used.add(index) && usedCards.add(candidate.card)) result[slot] = candidate
        }
        return result
    }
}
