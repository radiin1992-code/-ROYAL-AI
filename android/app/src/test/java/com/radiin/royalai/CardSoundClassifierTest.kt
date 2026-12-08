package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CardSoundClassifierTest {
    @Test fun refusesToGuessWithoutLabelledAudioTemplates() {
        val result = CardSoundClassifier(emptyList()).classify(1200.0, DoubleArray(8) { 0.125 })
        assertNull(result.cardId)
        assertEquals("no_labelled_templates", result.status)
    }

    @Test fun matchesOnlyWhenTemplateIsDistinctAndConfident() {
        val classifier = CardSoundClassifier(listOf(
            CardAudioTemplate("knight", 1200.0, listOf(1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0)),
            CardAudioTemplate("fireball", 5000.0, listOf(0.0,0.0,0.0,0.0,0.0,0.0,0.0,1.0))
        ), minimumSimilarity = 0.90, minimumMargin = 0.05)
        val result = classifier.classify(1200.0, doubleArrayOf(1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0))
        assertEquals("knight", result.cardId)
        assertEquals("template_match", result.status)
    }

    @Test fun rejectsInvalidAndAmbiguousFeatures() {
        val classifier = CardSoundClassifier(listOf(
            CardAudioTemplate("knight", 1200.0, listOf(1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0)),
            CardAudioTemplate("archers", 1200.0, listOf(1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0))
        ))
        assertNull(classifier.classify(Double.NaN, DoubleArray(8)).cardId)
        assertEquals("invalid_audio_features", classifier.classify(Double.NaN, DoubleArray(8)).status)
        val ambiguous = classifier.classify(1200.0, doubleArrayOf(1.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0))
        assertNull(ambiguous.cardId)
        assertEquals("ambiguous_audio_event", ambiguous.status)
    }
}
