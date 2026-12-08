package com.radiin.royalai

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.BroadcastReceiver
import android.content.IntentFilter
import android.content.ComponentName
import android.content.Intent
import android.content.ClipData
import android.content.ClipboardManager
import android.media.projection.MediaProjectionManager
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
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
    private var serviceState = Bundle()
    private val serviceStatusReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == RoyalAccessibilityService.ACTION_SERVICE_STATUS) {
                serviceState = intent.extras ?: Bundle()
                refresh()
            }
        }
    }

    companion object {
        private const val REQUEST_AUDIO_PERMISSION = 7401
        private const val REQUEST_MEDIA_PROJECTION = 7402
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val statusFilter = IntentFilter(RoyalAccessibilityService.ACTION_SERVICE_STATUS)
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(serviceStatusReceiver, statusFilter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(serviceStatusReceiver, statusFilter)
        }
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
        audioButton = Button(this).apply {
            text = "2. ENABLE GAME AUDIO (CONSENT)"
            setOnClickListener { requestGameAudioCapture() }
        }
        root.addView(audioButton)
        armButton = Button(this).apply {
            text = "3. START LIVE ANALYSIS"
            setOnClickListener {
                if (!isServiceConnected()) {
                    val enabled = isAccessibilityPermissionEnabled()
                    val message = if (enabled) {
                        "مجوز روشن است اما سرویس متصل نیست؛ در صفحه Accessibility سرویس ROYAL AI را خاموش و دوباره روشن کن."
                    } else {
                        "اول Accessibility را برای ROYAL AI فعال کن."
                    }
                    Toast.makeText(this@MainActivity, message, Toast.LENGTH_LONG).show()
                    startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                } else {
                    RoyalAccessibilityService.setAutomationEnabled(this@MainActivity, true)
                    refresh()
                    Toast.makeText(this@MainActivity, "در حال راه‌اندازی موتور و بررسی مدل‌ها؛ تا آماده‌شدن هیچ حرکتی انجام نمی‌شود.", Toast.LENGTH_LONG).show()
                }
            }
        }
        root.addView(armButton)
        root.addView(Button(this).apply {
            text = "COPY DIAGNOSTICS"
            setOnClickListener {
                val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
                clipboard.setPrimaryClip(ClipData.newPlainText("ROYAL AI diagnostics", details.text))
                Toast.makeText(this@MainActivity, "گزارش تشخیصی کپی شد؛ می‌توانی اینجا ارسالش کنی.", Toast.LENGTH_LONG).show()
            }
        })
        root.addView(Button(this).apply {
            text = "STOP ALL"
            setOnClickListener {
                RoyalAccessibilityService.setAutomationEnabled(this@MainActivity, false)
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
        sendBroadcast(Intent(RoyalAccessibilityService.ACTION_REQUEST_STATUS).setPackage(packageName))
    }

    override fun onPause() {
        diagnosticsHandler.removeCallbacks(diagnosticsRefresh)
        super.onPause()
    }

    override fun onDestroy() {
        diagnosticsHandler.removeCallbacks(diagnosticsRefresh)
        try { unregisterReceiver(serviceStatusReceiver) } catch (_: Exception) { }
        super.onDestroy()
    }

    private fun isServiceConnected(): Boolean {
        val heartbeat = serviceState.getLong("status_heartbeat_ms", 0L)
        return serviceState.getBoolean("service_connected", false) &&
            heartbeat > 0L && SystemClock.elapsedRealtime() - heartbeat < 3500L
    }

    private fun isAccessibilityPermissionEnabled(): Boolean {
        val accessibilityMasterEnabled = runCatching {
            Settings.Secure.getInt(contentResolver, Settings.Secure.ACCESSIBILITY_ENABLED, 0) == 1
        }.getOrDefault(false)
        if (!accessibilityMasterEnabled) return false
        val enabledServices = Settings.Secure.getString(
            contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        val expected = ComponentName(this, RoyalAccessibilityService::class.java).flattenToString()
        return enabledServices.split(':').any { it.equals(expected, ignoreCase = true) }
    }

    private fun refresh() {
        val state = serviceState
        val enabled = state.getBoolean("running", false)
        val connected = isServiceConnected()
        val permissionEnabled = isAccessibilityPermissionEnabled()
        val modelStatus = state.getString("model_validation_status", "not started") ?: "not started"
        val visionReady = modelStatus == "ready"
        val pythonStatus = state.getString("python_runtime_status", "not started") ?: "not started"
        // Keep this actionable: pressing Start while disconnected opens Android's
        // Accessibility page instead of leaving a permanently grey button.
        armButton.isEnabled = true
        status.text = when {
            enabled -> "LIVE ANALYSIS ACTIVE — REVIEW THE HIGHLIGHTED CARD AND TARGET"
            permissionEnabled && !connected -> "Accessibility permission is ON, but service is NOT CONNECTED"
            !permissionEnabled -> "Accessibility permission is OFF"
            pythonStatus.startsWith("failed") -> "Python runtime: $pythonStatus"
            modelStatus == "failed" -> "Model validation failed"
            pythonStatus != "ready" -> "Accessibility connected — runtime: $pythonStatus"
            !visionReady -> "Runtime ready; model validation: $modelStatus"
            else -> "Model integrity checks passed — ready for live mode"
        }
        details.text = buildString {
            append("Device: ")
            append(Build.MANUFACTURER)
            append(" ")
            append(Build.MODEL)
            append("\\nAndroid: ")
            append(Build.VERSION.RELEASE)
            append(" (API ")
            append(Build.VERSION.SDK_INT)
            append(")")
            append("\\nSupported ABIs: ")
            append(Build.SUPPORTED_ABIS.joinToString())
            append("\\nApp package: ")
            append(packageName)
            append("\\nApp version: ")
            append(packageManager.getPackageInfo(packageName, 0).versionName ?: "unknown")
            append("\\nAccessibility permission: ")
            append(if (permissionEnabled) "enabled in Android settings" else "disabled")
            append("\\nAccessibility runtime: ")
            append(if (connected) "connected" else "not connected")
            append("\\nAccessibility lifecycle history: ")
            append(runCatching {
                openFileInput("royal_ai_accessibility_lifecycle.txt").bufferedReader().use { it.readText().takeLast(12000) }
            }.getOrDefault("no lifecycle callbacks recorded"))
            append("\\n")
            append("\\nPrevious fatal crash: ")
            append(runCatching {
                openFileInput("royal_ai_accessibility_crash.txt").bufferedReader().use { it.readText().takeLast(6000) }
            }.getOrDefault("none"))
            append("\\nAudio: ")
            append(if (GameAudioCaptureService.isCapturing) "capturing game playback" else "not enabled")
            append("\nAudio capture uses Android's explicit screen-capture consent and does not use the microphone or save recordings.")
            append("\nVision diagnostics: ")
            append(state.getString("last_error", "none") ?: "none")
            append("\nService: ")
            append(if (connected) "connected" else "disconnected")
            append("\nPython runtime: ")
            append(state.getString("python_runtime_status", "not started") ?: "not started")
            append("\nModel validation: ")
            append(state.getString("model_validation_status", "not started") ?: "not started")
            append("\nForeground package: ")
            append(state.getString("current_foreground_package", "unknown") ?: "unknown")
            append("\nScreenshot: ")
            append(state.getString("screenshot_status", "not started") ?: "not started")
            append(" (")
            append(state.getInt("frame_width", 0))
            append(" x ")
            append(state.getInt("frame_height", 0))
            append(if (state.getInt("frame_height", 0) > state.getInt("frame_width", 0)) ", portrait)" else ", landscape)")
            append("\nLast vision attempt: ")
            append(if (state.getLong("last_inference_at_ms", 0L) == 0L) "never" else state.getLong("last_inference_at_ms", 0L).toString())
            append("\nVision attempts: ")
            append(state.getInt("vision_attempt_count", 0))
            append("\nDetections: ")
            append(state.getInt("detection_count", 0))
            append("\nHand recognition: ")
            append(state.getString("hand_recognition_status", "unknown") ?: "unknown")
            append("\nTower detections: ")
            append(state.getInt("tower_detection_count", 0))
            append("\nGame-state parsing: ")
            append(state.getString("game_state_status", "unknown") ?: "unknown")
            append("\nDecision: ")
            append(state.getString("last_decision", "none") ?: "none")
            append("\nPlacement stages: ")
            append(state.getString("placement_telemetry", "no telemetry") ?: "no telemetry")
            append("\nAction: ")
            append(state.getString("last_action_status", "not attempted") ?: "not attempted")
            append("\nProcessing latency: ")
            append(state.getLong("last_latency_ms", 0L))
            append(" ms")
            append("\nLast error: ")
            append(state.getString("last_error", "none") ?: "none")
            append("\n")
            if (!visionReady) {
                append("Live mode requires compatible battlefield and four-card-hand model assets. Audio features alone are not treated as card identities, so the app will not guess or spend elixir.")
            } else {
                append("Model files, checksums and tensor compatibility passed. Real-match recognition accuracy and device touch calibration are not yet verified. Watch the live diagnostics closely and press STOP ALL to halt immediately if a move is misplaced. The app reports observed towers without inventing tower HP.")
            }
        }
    }
}
