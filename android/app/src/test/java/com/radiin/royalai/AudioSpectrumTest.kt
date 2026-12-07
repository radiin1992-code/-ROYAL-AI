package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.PI
import kotlin.math.sin

class AudioSpectrumTest {
    @Test
    fun pureToneProducesExpectedSpectralCentroid() {
        val sampleRate = 16000
        val frequency = 1000.0
        val samples = ShortArray(2048) { index ->
            (sin(2.0 * PI * frequency * index / sampleRate) * 12000.0).toInt().toShort()
        }

        val (centroid, bands) = AudioSpectrum.calculate(samples, samples.size, sampleRate)

        assertTrue("centroid=$centroid", kotlin.math.abs(centroid - frequency) < 80.0)
        assertEquals(8, bands.size)
        assertEquals(1.0, bands.sum(), 1e-6)
    }

    @Test
    fun silenceProducesZeroCentroidAndZeroBandEnergy() {
        val samples = ShortArray(2048)
        val (centroid, bands) = AudioSpectrum.calculate(samples, samples.size, 16000)

        assertEquals(0.0, centroid, 0.0)
        assertEquals(0.0, bands.sum(), 0.0)
    }

    @Test
    fun invalidSampleRateIsRejected() {
        try {
            AudioSpectrum.calculate(ShortArray(2048), 2048, 0)
            throw AssertionError("Expected invalid sample rate to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected.
        }
    }
}
