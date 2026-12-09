package com.radiin.royalai

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private val diagnosticsHandler = Handler(Looper.getMainLooper())
    private val diagnosticsRefresh = object : Runnable {
        override fun run() {
            if (!isFinishing) refresh()
            diagnosticsHandler.postDelayed(this, 1000L)
        }
    }
    private lateinit var status: TextView
    private lateinit var details: TextView
    private lateinit var armButton: Button
    private lateinit var audioButton: Button

    companion object {
        private const val REQUEST_AUDIO_PERMISSION = 7401
        private const val REQUEST_MEDIA_PROJECTION = 7402
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(28, 36, 28, 36)
        }
        root.addView(TextView(this).apply {
            text = "ROYAL AI"
            textSize = 28f
            gravity = Gravity.CENTER
        })
        status = TextView(this).apply {
            textSize = 16f
            gravity = Gravity.CENTER
            setPadding(0, 20, 0, 16)
        }
        root.addView(status)
        root.addView(Button(this).apply {
            text = "1. Enable Accessibility"
            setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
        })
        root.addView(Button(this).apply {
            text = "OPEN CLASH ROYALE"
            setOnClickListener { openClashRoyale() }
        })
        audioButton = Button(this).apply {
            text = "2. ENABLE GAME AUDIO (CONSENT)"
            setOnClickListener { requestGameAudioCapture() }
        }
        root.addView(audioButton)
        armButton = Button(this).apply {
            text = "3. START LIVE AI"
            setOnClickListener {
                if (!RoyalAccessibilityService.serviceConnected) {
                    Toast.makeText(this@MainActivity, "اول Accessibility را برای ROYAL AI فعال کن", Toast.LENGTH_LONG).show()
                    startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                } else {
                    RoyalAccessibilityService.setAutomationEnabled(true)
                    refresh()
                    Toast.makeText(this@MainActivity, "Live AI started. Keep the game visible and monitor the live diagnostics.", Toast.LENGTH_LONG).show()
                }
            }
        }
        root.addView(armButton)
        root.addView(Button(this).apply {
            text = "STOP ALL"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(false)
                stopService(Intent(this@MainActivity, GameAudioCaptureService::class.java))
                refresh()
                Toast.makeText(this@MainActivity, "Automation and audio capture stopped", Toast.LENGTH_SHORT).show()
            }
        })
        details = TextView(this).apply {
            textSize = 14f
            setPadding(0, 24, 0, 0)
        }
        root.addView(details)
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            addView(root)
        }
        setContentView(scroll)
        refresh()
    }

    private fun openClashRoyale() {
        val launchIntent = packageManager.getLaunchIntentForPackage("com.supercell.clashroyale")
        if (launchIntent == null) {
            Toast.makeText(this, "Clash Royale روی این گوشی نصب نیست.", Toast.LENGTH_LONG).show()
            return
        }
        runCatching { startActivity(launchIntent) }.onFailure { error ->
            Toast.makeText(this, "بازکردن بازی ناموفق بود: ${error.javaClass.simpleName}", Toast.LENGTH_LONG).show()
        }
    }

    private fun requestGameAudioCapture() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQUEST_AUDIO_PERMISSION)
            return
        }
        val manager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        startActivityForResult(manager.createScreenCaptureIntent(), REQUEST_MEDIA_PROJECTION)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_AUDIO_PERMISSION) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                requestGameAudioCapture()
            } else {
                Toast.makeText(this, "برای دریافت صدای خود بازی، مجوز صوتی لازم است؛ میکروفون استفاده نمی‌شود.", Toast.LENGTH_LONG).show()
            }
        }
    }

    @Deprecated("Deprecated in Android API; retained for broad device compatibility")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQUEST_MEDIA_PROJECTION) {
            if (resultCode == RESULT_OK && data != null) {
                val service = Intent(this, GameAudioCaptureService::class.java).apply {
                    putExtra(GameAudioCaptureService.EXTRA_RESULT_CODE, resultCode)
                    putExtra(GameAudioCaptureService.EXTRA_RESULT_DATA, data)
                }
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(service) else startService(service)
                Toast.makeText(this, "Game audio capture enabled (if Clash Royale permits playback capture)", Toast.LENGTH_LONG).show()
            } else {
                Toast.makeText(this, "Audio capture permission was not granted", Toast.LENGTH_SHORT).show()
            }
        }
    }

    override fun onResume() {
        super.onResume()
        diagnosticsHandler.removeCallbacks(diagnosticsRefresh)
        diagnosticsHandler.post(diagnosticsRefresh)
    }

    override fun onPause() {
        diagnosticsHandler.removeCallbacks(diagnosticsRefresh)
        super.onPause()
    }

    private fun refresh() {
        val enabled = RoyalAccessibilityService.running
        val connected = RoyalAccessibilityService.serviceConnected
        val modelStatus = RoyalAccessibilityService.modelValidationStatus
        val visionReady = modelStatus == "ready"
        val pythonStatus = RoyalAccessibilityService.pythonRuntimeStatus
        armButton.isEnabled = connected && !enabled && modelStatus != "failed" &&
            modelStatus != "checking" && pythonStatus != "starting"
        status.text = when {
            enabled -> "LIVE AI ACTIVE — GAMEPLAY PERCEPTION IS STILL UNCALIBRATED"
            !connected -> "Accessibility service is OFF"
            modelStatus == "failed" -> "LIVE ACTIONS BLOCKED — " + OnDeviceVision.lastError
            modelStatus == "checking" -> "Checking vision models…"
            pythonStatus == "starting" -> "Starting AI runtime…"
            pythonStatus.startsWith("failed") -> "AI runtime failed — " + pythonStatus
            !visionReady -> "Accessibility connected — press START LIVE AI to initialize"
            else -> "Model integrity checks passed — ready for live mode"
        }
        details.text = buildString {
            append("Audio: ")
            append(if (GameAudioCaptureService.isCapturing) "capturing game playback" else "not enabled")
            append("\nAudio capture uses Android's explicit screen-capture consent and does not use the microphone or save recordings.")
            append("\nVision diagnostics: ")
            append(OnDeviceVision.lastError)
            append("\nService: ")
            append(if (connected) "connected" else "disconnected")
            append("\nPython runtime: ")
            append(RoyalAccessibilityService.pythonRuntimeStatus)
            append("\nForeground package: ")
            append(RoyalAccessibilityService.currentForegroundPackage)
            append("\nScreenshot: ")
            append(RoyalAccessibilityService.screenshotStatus)
            append(" (")
            append(RoyalAccessibilityService.frameWidth)
            append(" x ")
            append(RoyalAccessibilityService.frameHeight)
            append(if (RoyalAccessibilityService.frameHeight > RoyalAccessibilityService.frameWidth) ", portrait)" else ", landscape)")
            append("\nLast inference: ")
            append(if (RoyalAccessibilityService.lastInferenceAtMs == 0L) "never" else RoyalAccessibilityService.lastInferenceAtMs.toString())
            append("\nDetections: ")
            append(RoyalAccessibilityService.detectionCount)
            append("\nHand recognition: ")
            append(RoyalAccessibilityService.handRecognitionStatus)
            append("\nTower detections: ")
            append(RoyalAccessibilityService.towerDetectionCount)
            append("\nGame-state parsing: ")
            append(RoyalAccessibilityService.gameStateStatus)
            append("\nDecision: ")
            append(RoyalAccessibilityService.lastDecision)
            append("\nAction: ")
            append(RoyalAccessibilityService.lastActionStatus)
            append("\nProcessing latency: ")
            append(RoyalAccessibilityService.lastLatencyMs)
            append(" ms")
            append("\nLast error: ")
            append(RoyalAccessibilityService.lastError)
            append("\n")
            if (modelStatus == "failed" || !visionReady) {
                append("Live mode remains blocked until the model checks pass. Audio features alone are not treated as card identities, so the app will not guess or spend elixir.")
            } else {
                append("Model files, checksums and tensor compatibility passed. Real-match recognition accuracy and device touch calibration are not yet verified. Watch the live diagnostics closely and press STOP ALL to halt immediately if a move is misplaced. The app reports observed towers without inventing tower HP.")
            }
        }
    }
}
