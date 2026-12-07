package com.radiin.royalai

import kotlin.math.cos
import kotlin.math.ln
import kotlin.math.PI
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * Small radix-2 FFT feature extractor for 16 kHz mono playback frames.
 * Output is descriptive only; card identity requires a separate validated model.
 */
internal object AudioSpectrum {
    private const val FFT_SIZE = 2048
    private const val BAND_COUNT = 8

    fun calculate(samples: ShortArray, count: Int, sampleRate: Int): Pair<Double, DoubleArray> {
        require(sampleRate > 0) { "sampleRate must be positive" }
        val real = DoubleArray(FFT_SIZE)
        val imaginary = DoubleArray(FFT_SIZE)
        val used = minOf(count, samples.size, FFT_SIZE)
        if (used < 2) return Pair(0.0, DoubleArray(BAND_COUNT))

        for (i in 0 until used) {
            val window = 0.5 - 0.5 * cos(2.0 * PI * i / (used - 1))
            real[i] = (samples[i].toInt() / 32768.0) * window
        }

        var j = 0
        for (i in 1 until FFT_SIZE) {
            var bit = FFT_SIZE shr 1
            while ((j and bit) != 0) {
                j = j xor bit
                bit = bit shr 1
            }
            j = j xor bit
            if (i < j) {
                val temp = real[i]
                real[i] = real[j]
                real[j] = temp
                val imaginaryTemp = imaginary[i]
                imaginary[i] = imaginary[j]
                imaginary[j] = imaginaryTemp
            }
        }

        var length = 2
        while (length <= FFT_SIZE) {
            val angle = -2.0 * PI / length
            val stepReal = cos(angle)
            val stepImaginary = sin(angle)
            var start = 0
            while (start < FFT_SIZE) {
                var wr = 1.0
                var wi = 0.0
                val half = length shr 1
                for (offset in 0 until half) {
                    val even = start + offset
                    val odd = even + half
                    val tr = wr * real[odd] - wi * imaginary[odd]
                    val ti = wr * imaginary[odd] + wi * real[odd]
                    real[odd] = real[even] - tr
                    imaginary[odd] = imaginary[even] - ti
                    real[even] += tr
                    imaginary[even] += ti
                    val nextWr = wr * stepReal - wi * stepImaginary
                    wi = wr * stepImaginary + wi * stepReal
                    wr = nextWr
                }
                start += length
            }
            length = length shl 1
        }

        val nyquistBins = FFT_SIZE / 2
        val bandEnergy = DoubleArray(BAND_COUNT)
        var totalEnergy = 0.0
        var magnitudeSum = 0.0
        var weightedFrequency = 0.0
        for (bin in 1..nyquistBins) {
            val magnitudeSquared = real[bin] * real[bin] +
                imaginary[bin] * imaginary[bin]
            if (magnitudeSquared <= 0.0) continue
            val magnitude = sqrt(magnitudeSquared)
            val frequency = bin.toDouble() * sampleRate / FFT_SIZE
            totalEnergy += magnitudeSquared
            magnitudeSum += magnitude
            weightedFrequency += frequency * magnitude
            val band = minOf(BAND_COUNT - 1, ((bin - 1) * BAND_COUNT) / nyquistBins)
            bandEnergy[band] += magnitudeSquared
        }
        val centroid = if (magnitudeSum > 1e-12) weightedFrequency / magnitudeSum else 0.0
        val normalized = if (totalEnergy > 1e-12) {
            DoubleArray(BAND_COUNT) { bandEnergy[it] / totalEnergy }
        } else DoubleArray(BAND_COUNT)
        return Pair(centroid, normalized)
    }
}
