package com.radiin.royalai

data class TowerTextCandidate(val text: String, val centerX: Int, val centerY: Int)
data class TowerHealthReading(val hitPoints: Int?, val status: String)

/**
 * Parses numeric OCR labels spatially associated with a detected tower.
 * This module does not estimate a tower's health from its bar color/length;
 * it only reports an unambiguous OCR number near the supplied tower center.
 */
object TowerHealthReader {
    private val numberPattern = Regex("(?<![A-Za-z])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]{3,5})(?![A-Za-z])")

    fun parse(
        candidates: List<TowerTextCandidate>,
        towerCenterX: Int,
        towerCenterY: Int,
        frameWidth: Int,
        frameHeight: Int
    ): TowerHealthReading {
        if (frameWidth <= 0 || frameHeight <= 0 || frameWidth <= frameHeight) {
            return TowerHealthReading(null, "unsupported_frame_geometry")
        }
        val maxDx = (frameWidth * 0.18f).toInt()
        val maxDy = (frameHeight * 0.16f).toInt()
        val values = candidates.mapNotNull { candidate ->
            if (kotlin.math.abs(candidate.centerX - towerCenterX) > maxDx ||
                kotlin.math.abs(candidate.centerY - towerCenterY) > maxDy) return@mapNotNull null
            val matches = numberPattern.findAll(candidate.text).mapNotNull {
                it.groupValues[1].replace(",", "").toIntOrNull()
            }.filter { it in 1..100_000 }.toList()
            matches.singleOrNull()
        }.distinct()
        return when (values.size) {
            0 -> TowerHealthReading(null, "tower_hp_ocr_not_found")
            1 -> TowerHealthReading(values.single(), "tower_hp_ocr_parsed")
            else -> TowerHealthReading(null, "ambiguous_tower_hp_ocr")
        }
    }
}
