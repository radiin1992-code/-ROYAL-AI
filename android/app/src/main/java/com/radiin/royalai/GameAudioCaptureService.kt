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
        @Volatile var captureStatus: String = "not enabled"
            private set
        @Volatile var captureError: String = "none"
            private set
        @Volatile private var capturedFrames: Long = 0L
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
                put("capture_status", when {
                    !isCapturing -> captureStatus
                    lastReadAt == 0L -> "capture started; waiting for playback"
                    recent -> "sound activity detected"
                    else -> "capturing; no clear sound event"
                })
                put("capture_error", captureError)
                put("captured_frames", capturedFrames)
                put("rms", rmsValue)
                put("peak", peakValue)
                put("spectral_centroid_hz", spectralCentroidValue)
                put("spectral_bands", org.json.JSONArray(spectralBandsValue.toList()))
                put("last_sound_event_elapsed_ms", lastEventAt)
                put("last_audio_frame_elapsed_ms", lastReadAt)
                put("sound_event_age_ms", eventAge)
                put("sound_event_recent", recent)
                // No card label is emitted by generic spectral features.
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
            captureStatus = "permission data missing"
            captureError = "MediaProjection consent was not returned"
            stopSelf()
            return START_NOT_STICKY
        }
        captureStatus = "starting"
        captureError = "none"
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
        } catch (error: Exception) {
            captureError = "${error.javaClass.simpleName}: ${error.message ?: "audio capture failed"}"
            captureStatus = "failed"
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
            captureStatus = "Clash Royale is not installed"
            captureError = "Package com.supercell.clashroyale was not found"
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
        captureStatus = "capturing; waiting for game playback"
        capturedFrames = 0L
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
            val spectrum = AudioSpectrum.calculate(samples, count, sampleRate)
            val now = SystemClock.elapsedRealtime()
            rmsValue = rms
            peakValue = peak
            spectralCentroidValue = spectrum.first
            spectralBandsValue = spectrum.second
            lastReadAt = now
            capturedFrames += 1L
            val aboveNoise = rms > 0.012 && peak > 0.035
            if (aboveNoise && !wasAboveNoise) lastEventAt = now
            wasAboveNoise = aboveNoise
        }
        isCapturing = false
        if (captureStatus.startsWith("capturing")) captureStatus = "capture stopped"
    }

    private fun stopCapture() {
        keepReading = false
        try { recorder?.stop() } catch (_: Exception) { }
        try { recorder?.release() } catch (_: Exception) { }
        recorder = null
        try { projection?.stop() } catch (_: Exception) { }
        projection = null
        isCapturing = false
        if (captureStatus == "starting" || captureStatus.startsWith("capturing")) captureStatus = "stopped"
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
