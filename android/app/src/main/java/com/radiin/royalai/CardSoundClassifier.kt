package com.radiin.royalai

import kotlin.math.sqrt

data class CardAudioTemplate(
    val cardId: String,
    val centroidHz: Double,
    val normalizedBands: List<Double>
)

data class CardAudioMatch(
    val cardId: String?,
    val similarity: Double,
    val margin: Double,
    val status: String
)

/**
 * Conservative template matcher for short game-audio events.
 *
 * It deliberately returns UNKNOWN unless a caller supplies labelled templates
 * captured from real Clash Royale playback and the top match clears both
 * similarity and runner-up margin thresholds. No templates are bundled yet.
 */
class CardSoundClassifier(
    templates: List<CardAudioTemplate>,
    private val minimumSimilarity: Double = 0.94,
    private val minimumMargin: Double = 0.06
) {
    private val vectors = templates.mapNotNull { template ->
        if (template.cardId.isBlank() || !template.centroidHz.isFinite() ||
            template.centroidHz !in 0.0..8_000.0 || template.normalizedBands.size != 8 ||
            template.normalizedBands.any { !it.isFinite() || it < 0.0 }) null
        else template.cardId to vector(template.centroidHz, template.normalizedBands)
    }.groupBy({ it.first }, { it.second })

    fun classify(centroidHz: Double, bands: DoubleArray): CardAudioMatch {
        if (!centroidHz.isFinite() || centroidHz !in 0.0..8_000.0 ||
            bands.size != 8 || bands.any { !it.isFinite() || it < 0.0 }) {
            return CardAudioMatch(null, 0.0, 0.0, "invalid_audio_features")
        }
        if (vectors.isEmpty()) return CardAudioMatch(null, 0.0, 0.0, "no_labelled_templates")
        val sample = vector(centroidHz, bands.toList())
        val scores = vectors.mapValues { (_, templatesForCard) ->
            templatesForCard.maxOf { cosine(sample, it) }
        }.entries.sortedByDescending { it.value }
        val best = scores.first()
        val second = scores.getOrNull(1)?.value ?: 0.0
        val margin = best.value - second
        if (best.value < minimumSimilarity || margin < minimumMargin) {
            return CardAudioMatch(null, best.value, margin, "ambiguous_audio_event")
        }
        return CardAudioMatch(best.key, best.value, margin, "template_match")
    }

    private fun vector(centroidHz: Double, bands: List<Double>): DoubleArray =
        doubleArrayOf(centroidHz / 8_000.0) + bands.toDoubleArray()

    private fun cosine(a: DoubleArray, b: DoubleArray): Double {
        val dot = a.indices.sumOf { a[it] * b[it] }
        val normA = sqrt(a.sumOf { it * it })
        val normB = sqrt(b.sumOf { it * it })
        if (normA <= 1e-12 || normB <= 1e-12) return 0.0
        return (dot / (normA * normB)).coerceIn(0.0, 1.0)
    }
}
