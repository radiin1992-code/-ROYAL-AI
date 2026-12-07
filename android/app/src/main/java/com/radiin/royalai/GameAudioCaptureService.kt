package com.radiin.royalai

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioPlaybackCaptureConfiguration
import android.media.AudioRecord
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.sqrt

/**
 * Captures only Android playback audio after explicit MediaProjection consent.
 * No microphone input, audio files, network upload, or background recording.
 *
 * This first stage exposes acoustic event features. A card name is deliberately
 * NOT inferred until a licensed/validated per-card reference-template pack exists.
 */
class GameAudioCaptureService : Service() {
    companion object {
        const val EXTRA_RESULT_CODE = "projection_result_code"
        const val EXTRA_RESULT_DATA = "projection_result_data"
        private const val CHANNEL_ID = "royal_ai_game_audio"
        private const val NOTIFICATION_ID = 7403
        @Volatile var isCapturing: Boolean = false
            private set
        @Volatile private var rmsValue: Double = 0.0
        @Volatile private var peakValue: Double = 0.0
        @Volatile private var spectralCentroidValue: Double = 0.0
        @Volatile private var spectralBandsValue: DoubleArray = DoubleArray(8)
        @Volatile private var lastEventAt: Long = 0L
        @Volatile private var lastReadAt: Long = 0L

        fun snapshot(): JSONObject {
            val now = SystemClock.elapsedRealtime()
            val eventAge = if (lastEventAt > 0L) now - lastEventAt else -1L
            val recent = eventAge in 0L..1500L
            return JSONObject().apply {
                put("capture_active", isCapturing)
                put("rms", rmsValue)
                put("peak", peakValue)
                put("spectral_centroid_hz", spectralCentroidValue)
                put("spectral_bands", org.json.JSONArray(spectralBandsValue.toList()))
                put("last_sound_event_elapsed_ms", lastEventAt)
                put("last_audio_frame_elapsed_ms", lastReadAt)
                put("sound_event_age_ms", eventAge)
                put("sound_event_recent", recent)
                // No card label is emitted by generic energy/zero-crossing features.
                put("card_match", JSONObject.NULL)
                put("match_confidence", 0.0)
            }
        }
    }

    @Volatile private var keepReading = false
    private var projection: MediaProjection? = null
    private var recorder: AudioRecord? = null
    private var captureThread: Thread? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, 0) ?: 0
        val resultData = if (Build.VERSION.SDK_INT >= 33) {
            intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent?.getParcelableExtra(EXTRA_RESULT_DATA)
        }
        if (resultCode == 0 || resultData == null) {
            stopSelf()
            return START_NOT_STICKY
        }
        try {
            createNotificationChannel()
            val notification = buildNotification()
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }
            val manager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            projection = manager.getMediaProjection(resultCode, resultData)
            projection?.registerCallback(object : MediaProjection.Callback() {
                override fun onStop() {
                    stopCapture()
                }
            }, android.os.Handler(mainLooper))
            startPlaybackCapture()
        } catch (_: Exception) {
            stopCapture()
            stopSelf()
        }
        return START_NOT_STICKY
    }

    private fun startPlaybackCapture() {
        val gameUid = try {
            val info = packageManager.getApplicationInfo("com.supercell.clashroyale", 0)
            if (Build.VERSION.SDK_INT >= 24) info.uid else info.uid
        } catch (_: PackageManager.NameNotFoundException) {
            stopSelf()
            return
        }
        val activeProjection = projection ?: run { stopSelf(); return }
        val configBuilder = AudioPlaybackCaptureConfiguration.Builder(activeProjection)
            .addMatchingUid(gameUid)
            .addMatchingUsage(AudioAttributes.USAGE_GAME)
            .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
            .addMatchingUsage(AudioAttributes.USAGE_UNKNOWN)
        val config = configBuilder.build()
        val sampleRate = 16000
        val channelMask = AudioFormat.CHANNEL_IN_MONO
        val encoding = AudioFormat.ENCODING_PCM_16BIT
        val minBytes = AudioRecord.getMinBufferSize(sampleRate, channelMask, encoding)
        require(minBytes > 0)
        val format = AudioFormat.Builder()
            .setEncoding(encoding)
            .setSampleRate(sampleRate)
            .setChannelMask(channelMask)
            .build()
        val audioRecord = AudioRecord.Builder()
            .setAudioFormat(format)
            .setBufferSizeInBytes(maxOf(minBytes * 2, 8192))
            .setAudioPlaybackCaptureConfig(config)
            .build()
        require(audioRecord.state == AudioRecord.STATE_INITIALIZED)
        recorder = audioRecord
        keepReading = true
        audioRecord.startRecording()
        isCapturing = true
        captureThread = Thread({ readLoop(audioRecord, sampleRate) }, "RoyalAIGameAudio").apply { start() }
    }

    private fun readLoop(audioRecord: AudioRecord, sampleRate: Int) {
        val samples = ShortArray(2048)
        var wasAboveNoise = false
        while (keepReading) {
            val count = try {
                audioRecord.read(samples, 0, samples.size, AudioRecord.READ_BLOCKING)
            } catch (_: Exception) { -1 }
            if (count <= 0) {
                if (!keepReading) break
                continue
            }
            var sumSquares = 0.0
            var peak = 0.0
            for (i in 0 until count) {
                val value = samples[i].toInt() / 32768.0
                val magnitude = abs(value)
                sumSquares += value * value
                if (magnitude > peak) peak = magnitude
            }
            val rms = sqrt(sumSquares / count)
            // Real FFT-derived spectral centroid and normalized band energies.
            // These are acoustic descriptors only; they do not identify a card.
            val spectrum = calculateSpectrum(samples, count, sampleRate)
            val now = SystemClock.elapsedRealtime()
            rmsValue = rms
            peakValue = peak
            spectralCentroidValue = spectrum.first
            spectralBandsValue = spectrum.second
            lastReadAt = now
            val aboveNoise = rms > 0.012 && peak > 0.035
            if (aboveNoise && !wasAboveNoise) lastEventAt = now
            wasAboveNoise = aboveNoise
        }
        isCapturing = false
    }

    /**
     * Radix-2 FFT over a Hann-windowed PCM frame.
     * Returns a true magnitude-weighted spectral centroid (Hz) and eight
     * normalized frequency-band energies. No card label is inferred here.
     */
    private fun calculateSpectrum(
        samples: ShortArray,
        count: Int,
        sampleRate: Int
    ): Pair<Double, DoubleArray> {
        val size = 2048
        val real = DoubleArray(size)
        val imaginary = DoubleArray(size)
        val used = minOf(count, size)
        if (used < 2) return Pair(0.0, DoubleArray(8))

        for (i in 0 until used) {
            val hann = 0.5 - 0.5 * kotlin.math.cos(2.0 * Math.PI * i / (used - 1))
            real[i] = (samples[i].toInt() / 32768.0) * hann
        }

        var j = 0
        for (i in 1 until size) {
            var bit = size shr 1
            while ((j and bit) != 0) {
                j = j xor bit
                bit = bit shr 1
            }
            j = j xor bit
            if (i < j) {
                val temp = real[i]; real[i] = real[j]; real[j] = temp
                val imagTemp = imaginary[i]; imaginary[i] = imaginary[j]; imaginary[j] = imagTemp
            }
        }

        var length = 2
        while (length <= size) {
            val angle = -2.0 * Math.PI / length
            val stepReal = kotlin.math.cos(angle)
            val stepImaginary = kotlin.math.sin(angle)
            var start = 0
            while (start < size) {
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

        val nyquistBins = size / 2
        val bandEnergy = DoubleArray(8)
        var totalEnergy = 0.0
        var magnitudeSum = 0.0
        var weightedFrequency = 0.0
        for (bin in 1..nyquistBins) {
            val magnitudeSquared = real[bin] * real[bin] +
                imaginary[bin] * imaginary[bin]
            if (magnitudeSquared <= 0.0) continue
            val magnitude = kotlin.math.sqrt(magnitudeSquared)
            val frequency = bin.toDouble() * sampleRate / size
            totalEnergy += magnitudeSquared
            magnitudeSum += magnitude
            weightedFrequency += frequency * magnitude
            val band = minOf(7, ((bin - 1) * 8) / nyquistBins)
            bandEnergy[band] += magnitudeSquared
        }
        val centroid = if (magnitudeSum > 1e-12) {
            weightedFrequency / magnitudeSum
        } else 0.0
        val normalized = if (totalEnergy > 1e-12) {
            DoubleArray(8) { bandEnergy[it] / totalEnergy }
        } else DoubleArray(8)
        return Pair(centroid, normalized)
    }

    private fun stopCapture() {
        keepReading = false
        try { recorder?.stop() } catch (_: Exception) { }
        try { recorder?.release() } catch (_: Exception) { }
        recorder = null
        try { projection?.stop() } catch (_: Exception) { }
        projection = null
        isCapturing = false
        captureThread?.interrupt()
        captureThread = null
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(CHANNEL_ID, "ROYAL AI game audio", NotificationManager.IMPORTANCE_LOW)
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL_ID) else Notification.Builder(this)
        return builder
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("ROYAL AI game audio capture")
            .setContentText("Capturing Clash Royale playback audio after your approval")
            .setOngoing(true)
            .build()
    }

    override fun onDestroy() {
        stopCapture()
        super.onDestroy()
    }
}
