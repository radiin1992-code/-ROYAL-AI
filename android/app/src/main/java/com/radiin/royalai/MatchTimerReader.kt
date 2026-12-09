package com.radiin.royalai

/**
 * Parses only timer-like OCR candidates from the expected top-center HUD region.
 * It does not perform OCR; OCR acquisition and this deterministic parser remain
 * independently testable.
 */
data class TimerCandidate(
    val text: String,
    val centerX: Int,
    val centerY: Int
)

data class TimerReading(val seconds: Int?, val status: String)

object MatchTimerReader {
    private val pattern = Regex("\\b([0-2]?\\d):([0-5]\\d)\\b")

    fun parse(candidates: List<TimerCandidate>, frameWidth: Int, frameHeight: Int): TimerReading {
        if (frameWidth <= 0 || frameHeight <= 0 || frameWidth <= frameHeight) {
            return TimerReading(null, "unsupported_frame_geometry")
        }
        val minX = (frameWidth * 0.30f).toInt()
        val maxX = (frameWidth * 0.70f).toInt()
        val maxY = (frameHeight * 0.25f).toInt()
        val matches = candidates.mapNotNull { candidate ->
            if (candidate.centerX !in minX..maxX || candidate.centerY !in 0..maxY) return@mapNotNull null
            val match = pattern.find(candidate.text.trim()) ?: return@mapNotNull null
            val minutes = match.groupValues[1].toIntOrNull() ?: return@mapNotNull null
            val seconds = match.groupValues[2].toIntOrNull() ?: return@mapNotNull null
            minutes * 60 + seconds
        }.distinct()
        return when (matches.size) {
            0 -> TimerReading(null, "timer_not_found")
            1 -> TimerReading(matches.single(), "ocr_candidate_parsed")
            else -> TimerReading(null, "ambiguous_timer_candidates")
        }
    }
}
