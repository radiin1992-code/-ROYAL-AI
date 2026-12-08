package com.radiin.royalai

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.BroadcastReceiver
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Bitmap
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Display
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

class RoyalAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var running: Boolean = false
        @Volatile var serviceConnected: Boolean = false
        @Volatile var pythonRuntimeStatus: String = "not started"
        @Volatile var frameWidth: Int = 0
        @Volatile var frameHeight: Int = 0
        @Volatile var screenshotStatus: String = "not started"
        @Volatile var currentForegroundPackage: String = "unknown"
        @Volatile var lastInferenceAtMs: Long = 0L
        @Volatile var visionAttemptCount: Int = 0
        @Volatile var detectionCount: Int = 0
        @Volatile var towerDetectionCount: Int = 0
        @Volatile var handRecognitionStatus: String = "unknown"
        @Volatile var gameStateStatus: String = "unknown"
        @Volatile var lastDecision: String = "none"
        @Volatile var lastActionStatus: String = "not attempted"
        @Volatile var lastLatencyMs: Long = 0L
        @Volatile var lastError: String = "none"
        @Volatile var modelValidationStatus: String = "not started"
        @Volatile private var runtimeStartRequested: Boolean = false
        @Volatile private var crashHandlerInstalled: Boolean = false
        const val ACTION_SET_AUTOMATION = "com.radiin.royalai.SET_AUTOMATION"
        const val ACTION_REQUEST_STATUS = "com.radiin.royalai.REQUEST_SERVICE_STATUS"
        const val ACTION_SERVICE_STATUS = "com.radiin.royalai.SERVICE_STATUS"
        const val EXTRA_ENABLED = "enabled"
        private const val GAME_PACKAGE = "com.supercell.clashroyale"

        // Package-scoped broadcasts connect the activity and accessibility service.
        fun setAutomationEnabled(context: Context, enabled: Boolean) {
            context.sendBroadcast(
                Intent(ACTION_SET_AUTOMATION)
                    .setPackage(context.packageName)
                    .putExtra(EXTRA_ENABLED, enabled)
            )
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val commandReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                ACTION_SET_AUTOMATION -> {
                    val enable = intent.getBooleanExtra(EXTRA_ENABLED, false)
                    if (enable && !running) runtimeStartRequested = true
                    if (!enable) runtimeStartRequested = false
                    running = enable
                    if (!enable) {
                        pendingCard = null
                        pendingSlot = -1
                        gestureBusy.set(false)
                        placementScheduled.set(false)
                    }
                    mainHandler.removeCallbacks(loop)
                    if (serviceConnected) mainHandler.post(loop)
                    publishStatus()
                }
                ACTION_REQUEST_STATUS -> publishStatus()
            }
        }
    }
    private val frameBusy = AtomicBoolean(false)
    private val gestureBusy = AtomicBoolean(false)
    private val placementScheduled = AtomicBoolean(false)
    private val previewDelegate = lazy(LazyThreadSafetyMode.NONE) { PlacementPreviewOverlay(this) }
    private val preview by previewDelegate
    @Volatile private var lastPackage: String? = null
    @Volatile private var lastPackageEventAtMs: Long = 0L
    @Volatile private var pythonReady = false
    @Volatile private var modelAssetsReady = false
    @Volatile private var pendingCard: String? = null
    @Volatile private var pendingSlot: Int = -1
    @Volatile private var pendingAtMs: Long = 0L
    @Volatile private var blockedCard: String? = null
    @Volatile private var blockedSlot: Int = -1
    @Volatile private var blockedUntilMs: Long = 0L
    @Volatile private var blockedAttempts: Int = 0
    @Volatile private var lastGestureAtMs: Long = 0L
    @Volatile private var lastFrameWidth: Int = 0
    @Volatile private var lastFrameHeight: Int = 0
    private val visionDelegate = lazy(LazyThreadSafetyMode.NONE) { OnDeviceVision(applicationContext) }
    private val vision by visionDelegate

    override fun onCreate() {
        super.onCreate()
        recordLifecycle("onCreate: entered")
        installCrashRecorder()
        try {
            val filter = IntentFilter().apply {
                addAction(ACTION_SET_AUTOMATION)
                addAction(ACTION_REQUEST_STATUS)
            }
            if (Build.VERSION.SDK_INT >= 33) {
                registerReceiver(commandReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
            } else {
                @Suppress("DEPRECATION")
                registerReceiver(commandReceiver, filter)
            }
            recordLifecycle("onCreate: receiver registered")
        } catch (error: Throwable) {
            recordLifecycle("onCreate: failed", error)
            throw error
        }
    }

    private fun recordLifecycle(stage: String, error: Throwable? = null) {
        try {
            synchronized(RoyalAccessibilityService::class.java) {
                val name = "royal_ai_accessibility_lifecycle.txt"
                if (getFileStreamPath(name).length() > 24000L) deleteFile(name)
                val mode = if (getFileStreamPath(name).exists()) MODE_APPEND else MODE_PRIVATE
                openFileOutput(name, mode).bufferedWriter().use { out ->
                    out.append("${System.currentTimeMillis()} | ${Thread.currentThread().name} | $stage")
                    if (error != null) out.append(" | ${error.javaClass.name}: ${error.message}")
                    out.newLine()
                    if (error != null) {
                        error.stackTrace.take(8).forEach { frame ->
                            out.write("    at " + frame.toString())
                            out.newLine()
                        }
                    }
                }
            }
        } catch (_: Throwable) { }
    }

    private fun installCrashRecorder() {
        if (crashHandlerInstalled) return
        synchronized(RoyalAccessibilityService::class.java) {
            if (crashHandlerInstalled) return
            val previousHandler = Thread.getDefaultUncaughtExceptionHandler()
            val appContext = applicationContext
            Thread.setDefaultUncaughtExceptionHandler { thread, error ->
                try {
                    synchronized(RoyalAccessibilityService::class.java) {
                        appContext.openFileOutput("royal_ai_accessibility_crash.txt", Context.MODE_PRIVATE)
                            .bufferedWriter().use { out ->
                                out.appendLine("Thread: ${thread.name}")
                                out.appendLine("Time: ${System.currentTimeMillis()}")
                                out.appendLine(error.stackTraceToString())
                            }
                        appContext.openFileOutput("royal_ai_accessibility_lifecycle.txt", Context.MODE_APPEND)
                            .bufferedWriter().use { out ->
                                out.appendLine("${System.currentTimeMillis()} | ${thread.name} | UNCAUGHT ${error.javaClass.name}: ${error.message}")
                                error.stackTrace.take(12).forEach { out.appendLine("    at $it") }
                            }
                    }
                } catch (_: Throwable) { }
                previousHandler?.uncaughtException(thread, error)
            }
            crashHandlerInstalled = true
        }
    }

    override fun onServiceConnected() {
        recordLifecycle("onServiceConnected: entered")
        try {
            super.onServiceConnected()
            serviceConnected = true
            recordLifecycle("onServiceConnected: framework callback completed")
            publishStatus()
        // Keep Accessibility binding lightweight. Python initialization and the
        // three TFLite interpreter validations can allocate substantial memory;
        // doing that during system binding can make Android mark the service
        // "Not working". They are started only after the user presses START LIVE AI.
        pythonRuntimeStatus = "not started"
        modelValidationStatus = "not started"
        pythonReady = false
        modelAssetsReady = false
            runtimeStartRequested = false
            mainHandler.post(loop)
            recordLifecycle("onServiceConnected: loop scheduled")
        } catch (error: Throwable) {
            serviceConnected = false
            lastError = "Service connection failed: ${error.javaClass.simpleName}: ${error.message}"
            recordLifecycle("onServiceConnected: failed", error)
            throw error
        }
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        try {
            event?.packageName?.toString()?.let { observedPackage ->
                // Events emitted by ROYAL AI itself (including its optional overlay)
                // must never replace the last observed external application.
                if (observedPackage != packageName) {
                    lastPackage = observedPackage
                    lastPackageEventAtMs = SystemClock.elapsedRealtime()
                }
            }
            currentForegroundPackage = lastPackage ?: "unknown"
        } catch (error: Throwable) {
            lastError = "Accessibility event callback recovered: ${error.javaClass.simpleName}: ${error.message}"
            recordLifecycle("onAccessibilityEvent: recovered", error)
        }
    }

    override fun onInterrupt() {
        recordLifecycle("onInterrupt: called by Android")
        running = false
        runtimeStartRequested = false
        pendingCard = null
        pendingSlot = -1
        gestureBusy.set(false)
        placementScheduled.set(false)
        mainHandler.removeCallbacks(loop)
        if (previewDelegate.isInitialized()) {
            mainHandler.post { runCatching { preview.hide() } }
        }
        lastActionStatus = "service interrupted by Android"
        publishStatus()
    }

    override fun onUnbind(intent: Intent?): Boolean {
        recordLifecycle("onUnbind: called by Android")
        serviceConnected = false
        running = false
        runtimeStartRequested = false
        pendingCard = null
        pendingSlot = -1
        gestureBusy.set(false)
        placementScheduled.set(false)
        mainHandler.removeCallbacksAndMessages(null)
        if (previewDelegate.isInitialized()) {
            runCatching { preview.hide() }
        }
        lastActionStatus = "Accessibility service unbound by Android"
        publishStatus()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        recordLifecycle("onDestroy: entered")
        serviceConnected = false
        running = false
        pythonReady = false
        pythonRuntimeStatus = "stopped"
        modelValidationStatus = "not started"
        runtimeStartRequested = false
        mainHandler.removeCallbacksAndMessages(null)
        try { unregisterReceiver(commandReceiver) } catch (_: Exception) { }
        // Do not initialize optional components during service teardown.
        if (previewDelegate.isInitialized()) {
            try { preview.hide() } catch (_: Exception) { }
        }
        worker.shutdownNow()
        if (visionDelegate.isInitialized()) {
            try { vision.close() } catch (_: Exception) { }
        }
        publishStatus()
        super.onDestroy()
        recordLifecycle("onDestroy: completed")
    }

    private fun publishStatus() {
        try {
            val statusIntent = Intent(ACTION_SERVICE_STATUS).setPackage(packageName).apply {
                putExtra("service_connected", serviceConnected)
                putExtra("status_heartbeat_ms", SystemClock.elapsedRealtime())
                putExtra("running", running)
                putExtra("python_runtime_status", pythonRuntimeStatus)
                putExtra("model_validation_status", modelValidationStatus)
                putExtra("current_foreground_package", currentForegroundPackage)
                putExtra("screenshot_status", screenshotStatus)
                putExtra("frame_width", frameWidth)
                putExtra("frame_height", frameHeight)
                putExtra("last_inference_at_ms", lastInferenceAtMs)
                putExtra("vision_attempt_count", visionAttemptCount)
                putExtra("detection_count", detectionCount)
                putExtra("hand_recognition_status", handRecognitionStatus)
                putExtra("tower_detection_count", towerDetectionCount)
                putExtra("game_state_status", gameStateStatus)
                putExtra("last_decision", lastDecision)
                putExtra("last_action_status", lastActionStatus)
                putExtra("last_latency_ms", lastLatencyMs)
                putExtra("last_error", lastError)
                putExtra("placement_telemetry", PlacementTelemetry.snapshot())
            }
            sendBroadcast(statusIntent)
        } catch (_: Exception) { }
    }

    private fun hidePreviewIfInitialized() {
        if (!previewDelegate.isInitialized()) return
        try {
            preview.hide()
        } catch (error: Exception) {
            lastError = "Preview cleanup failed: ${error.javaClass.simpleName}: ${error.message}"
        }
    }

    private fun isGameForeground(): Boolean {
        val ownPackage = packageName
        // Accessibility overlays can become the active root window even while
        // the game remains visible underneath. Prefer the actual game window
        // from the interactive-window list, and never treat our own window as
        // proof that the game is foreground.
        val visibleGameWindow = windows?.any { window ->
            window.root?.packageName?.toString() == GAME_PACKAGE
        } == true
        val rawRootPackage = rootInActiveWindow?.packageName?.toString()
        val rootPackage = rawRootPackage?.takeIf { it != ownPackage }
        val eventAgeMs = SystemClock.elapsedRealtime() - lastPackageEventAtMs
        val gameForeground = when {
            rawRootPackage == ownPackage -> false
            rootPackage != null -> ForegroundGuard.isGameForeground(
                rootPackage = rootPackage,
                lastEventPackage = lastPackage,
                lastEventAgeMs = eventAgeMs,
                gamePackage = GAME_PACKAGE,
                ownPackage = ownPackage
            )
            visibleGameWindow -> true
            else -> ForegroundGuard.isGameForeground(
                rootPackage = null,
                lastEventPackage = lastPackage,
                lastEventAgeMs = eventAgeMs,
                gamePackage = GAME_PACKAGE,
                ownPackage = ownPackage
            )
        }
        currentForegroundPackage = when {
            rawRootPackage == ownPackage -> ownPackage
            rootPackage != null -> rootPackage
            visibleGameWindow -> GAME_PACKAGE
            lastPackage != null && eventAgeMs in 0L..ForegroundGuard.MAX_EVENT_AGE_MS -> lastPackage!!
            else -> "unknown"
        }
        return gameForeground
    }

    private val loop = object : Runnable {
        override fun run() {
            try {
            val pendingNow = pendingCard
            if (running && pendingNow != null &&
                SystemClock.elapsedRealtime() - pendingAtMs > 5000L) {
                // A failed screenshot/OCR frame must not leave the gesture lock
                // held forever. Release it even when no valid state reaches the
                // normal hand-transition timeout path.
                pendingCard = null
                pendingSlot = -1
                placementScheduled.set(false)
                gestureBusy.set(false)
            }
            if (!running) {
                pendingCard = null
                pendingSlot = -1
                blockedCard = null
                blockedSlot = -1
                blockedUntilMs = 0L
                blockedAttempts = 0
                gestureBusy.set(false)
                placementScheduled.set(false)
                // Do not touch the lazy preview property during service startup.
                // Constructing an optional overlay while idle can break binding
                // on OEM WindowManager implementations and mark the service dead.
                hidePreviewIfInitialized()
            }
            if (running && runtimeStartRequested) {
                runtimeStartRequested = false
                pythonRuntimeStatus = "starting"
                modelValidationStatus = "checking"
                worker.execute {
                    try {
                        if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                        Python.getInstance().getModule("royal_ai.android_runtime").callAttr("health_check")
                        pythonReady = true
                        pythonRuntimeStatus = "ready"
                    } catch (error: Throwable) {
                        pythonReady = false
                        pythonRuntimeStatus = "failed: ${error.javaClass.simpleName}: ${error.message}"
                        lastError = "Python runtime startup failed: ${error.javaClass.simpleName}: ${error.message}"
                    }
                    if (pythonReady) {
                        try {
                            modelAssetsReady = OnDeviceVision.hasRequiredAssets(applicationContext)
                            modelValidationStatus = if (modelAssetsReady) "ready" else "failed"
                            if (!modelAssetsReady) lastError = OnDeviceVision.lastError
                        } catch (error: Throwable) {
                            modelAssetsReady = false
                            modelValidationStatus = "failed"
                            lastError = "Model startup failed: ${error.javaClass.simpleName}: ${error.message}"
                        }
                    } else {
                        modelAssetsReady = false
                        modelValidationStatus = "not run"
                    }
                    if (!pythonReady || !modelAssetsReady) {
                        running = false
                        lastActionStatus = "blocked: runtime/model initialization failed"
                    }
                }
            }
            val modelsReady = modelAssetsReady
            if (running && !modelsReady && OnDeviceVision.lastError.isNotBlank() &&
                modelValidationStatus == "failed") lastError = OnDeviceVision.lastError
            if (running && modelsReady &&
                pythonReady && Build.VERSION.SDK_INT >= 30 &&
                isGameForeground() && frameBusy.compareAndSet(false, true)) {
                try {
                    takeScreenshot(Display.DEFAULT_DISPLAY, worker, object : TakeScreenshotCallback {
                    override fun onSuccess(screenshot: ScreenshotResult) {
                        screenshotStatus = "captured"
                        var frame: Bitmap? = null
                        try {
                            val buffer = screenshot.hardwareBuffer
                            try {
                                frame = Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace)
                                    ?.copy(Bitmap.Config.ARGB_8888, false)
                            } finally {
                                buffer.close()
                            }
                            val copy = frame ?: run {
                                screenshotStatus = "failed: hardware buffer could not be copied"
                                lastError = screenshotStatus
                                frameBusy.set(false)
                                return
                            }
                            worker.execute {
                                try {                                    val startedAt = SystemClock.elapsedRealtime()
                                    lastInferenceAtMs = System.currentTimeMillis()
                                    visionAttemptCount += 1
                                    val state = analyzeFrame(copy)
                                    lastLatencyMs = SystemClock.elapsedRealtime() - startedAt
                                    if (state != null) {
                                        detectionCount = state.optJSONArray("tracked_units")?.length() ?: 0
                                        towerDetectionCount = state.optJSONArray("visible_towers")?.length() ?: 0
                                        val slotsForStatus = state.optJSONArray("hand_slots")
                                        handRecognitionStatus = if (slotsForStatus != null &&
                                            (0 until slotsForStatus.length()).any { !slotsForStatus.isNull(it) }) {
                                            "recognized"
                                        } else "uncertain"
                                        gameStateStatus = if (state.optBoolean("ready", false)) "valid" else
                                            state.optString("reason", "not ready")
                                        lastDecision = state.optJSONObject("action")?.toString()
                                            ?: state.optString("reason", "none")
                                        lastError = "none"
                                    }
                                    if (state == null) {
                                        detectionCount = 0
                                        towerDetectionCount = 0
                                        handRecognitionStatus = "unknown"
                                        lastDecision = "none"
                                    }
                                    if (state != null) {
                                        mainHandler.post {
                                            if (!running || !isGameForeground()) return@post
                                            val now = SystemClock.elapsedRealtime()
                                            val slots = state.optJSONArray("hand_slots")
                                            val pending = pendingCard
                                            if (pending != null) {
                                                val slotObserved = slots != null && pendingSlot in 0 until slots.length()
                                                val currentSlotCard = if (slotObserved) slots!!.optString(pendingSlot).takeIf { it.isNotBlank() } else null
                                                val sameSlotStillHasCard = currentSlotCard == pending
                                                val cardConsumptionConfirmed = PlacementTelemetry.confirmsCardConsumed(
                                                    slotObserved, currentSlotCard, pending
                                                )
                                                // A missing/empty/uncertain slot is NOT proof of consumption.
                                                // Require a positively recognized replacement card in that slot.
                                                if (cardConsumptionConfirmed) {
                                                    PlacementTelemetry.record(PlacementTelemetry.Stage.CARD_PLAY_CONFIRMED)
                                                    lastActionStatus = "CARD_PLAY_CONFIRMED: replacement card recognized in hand slot"
                                                }
                                                if (sameSlotStillHasCard &&
                                                    now - pendingAtMs < 3200L) return@post
                                                if (sameSlotStillHasCard) {
                                                    lastActionStatus = "unconfirmed: card remained in hand; retry blocked"
                                                    // Latch an unconfirmed placement until the hand slot changes.
                                                    blockedAttempts = PlacementRetryGuard.nextAttempt(
                                                        pending, pendingSlot, blockedCard, blockedSlot, blockedAttempts
                                                    )
                                                    blockedCard = pending
                                                    blockedSlot = pendingSlot
                                                    blockedUntilMs = now + 2400L
                                                }
                                                pendingCard = null
                                                pendingSlot = -1
                                            }
                                            val command = state.optJSONObject("command")
                                            val blocked = blockedCard
                                            if (blocked != null) {
                                                val stillInSlot = slots != null &&
                                                    blockedSlot in 0 until slots.length() &&
                                                    slots.optString(blockedSlot) == blocked
                                                val sameBlockedCommand = command != null &&
                                                    command.optString("card") == blocked &&
                                                    command.optInt("slot", -1) == blockedSlot
                                                // Pause retries briefly, then allow a bounded number of
                                                // attempts. A timer alone never proves that the game consumed
                                                // the card; after the retry budget, wait for a hand-slot change.
                                                if (stillInSlot && sameBlockedCommand &&
                                                    PlacementRetryGuard.shouldBlockRetry(
                                                        command.optString("card"),
                                                        command.optInt("slot", -1),
                                                        blockedCard,
                                                        blockedSlot,
                                                        blockedUntilMs,
                                                        now,
                                                        blockedAttempts
                                                    )) return@post
                                                if (!stillInSlot) {
                                                    blockedCard = null
                                                    blockedSlot = -1
                                                    blockedUntilMs = 0L
                                                    blockedAttempts = 0
                                                    lastActionStatus = "hand slot changed; retry guard released"
                                                }
                                            }
                                            val action = state.optJSONObject("action")
                                            val commandExpiry = command?.optLong("expires_at_ms", 0L) ?: 0L
                                            val commandFresh = commandExpiry > System.currentTimeMillis() &&
                                                commandExpiry <= System.currentTimeMillis() + 5000L
                                            if (command != null && !commandFresh) {
                                                lastActionStatus = "blocked: command is missing a valid freshness deadline"
                                            }
                                            val blockedSlotStillVisible = slots != null &&
                                                blockedSlot in 0 until slots.length() &&
                                                slots.optString(blockedSlot) == blockedCard
                                            val commandAllowed = command != null &&
                                                PlacementRetryGuard.shouldDispatch(
                                                    command.optString("card"),
                                                    command.optInt("slot", -1),
                                                    blockedCard,
                                                    blockedSlot,
                                                    blockedSlotStillVisible,
                                                    blockedUntilMs,
                                                    now,
                                                    blockedAttempts
                                                )
                                            if (command != null && commandFresh && pendingCard == null &&
                                                commandAllowed &&
                                                now - lastGestureAtMs >= 1200L &&
                                                placementScheduled.compareAndSet(false, true)) {
                                                command.put("card", action?.optString("card", "") ?: "")
                                                command.put("lane", action?.optString("lane", "") ?: "")
                                                command.put("placement", action?.optString("placement", "") ?: "")
                                                val x = command.optDouble("x", -1.0).toFloat()
                                                val y = command.optDouble("y", -1.0).toFloat()
                                                val card = command.optString("card", "card")
                                                val lane = command.optString("lane", "lane")
                                                val zone = command.optString("placement", "placement")
                                                val opponent = state.optJSONObject("opponent")
                                                val recentEnemy = opponent?.optJSONArray("recently_played")
                                                val enemySummary = if (recentEnemy == null || recentEnemy.length() == 0) {
                                                    "enemy: observing"
                                                } else {
                                                    val from = (recentEnemy.length() - 3).coerceAtLeast(0)
                                                    (from until recentEnemy.length()).joinToString(", ") {
                                                        recentEnemy.optString(it)
                                                    }.let { "enemy: $it" }
                                                }
                                                if (x in 0.03f..0.97f && y in 0.12f..0.82f) {
                                                    lastActionStatus = "recommendation generated: $card; awaiting selection"
                                                    try {
                                                        preview.show(x, y, "AI • $card • $lane • $zone • $enemySummary")
                                                    } catch (error: Exception) {
                                                        // A preview overlay is optional; overlay failures must not
                                                        // disable the actual accessibility service.
                                                        lastError = "Preview overlay failed: ${error.javaClass.simpleName}: ${error.message}"
                                                    }
                                                    // Recommendation-only mode: keep the highlighted card and
                                                    // target visible long enough for the player to act manually.
                                                    // No Accessibility gestures are dispatched.
                                                    mainHandler.postDelayed({
                                                        if (running && isGameForeground() &&
                                                            System.currentTimeMillis() < commandExpiry) {
                                                            lastActionStatus = "recommendation displayed; manual action required"
                                                        } else {
                                                            preview.hide()
                                                            lastActionStatus = "recommendation expired"
                                                        }
                                                        placementScheduled.set(false)
                                                        publishStatus()
                                                    }, 2200L)
                                                } else {
                                                    placementScheduled.set(false)
                                                }
                                            }
                                        }
                                    }
                                } finally {
                                    copy.recycle()
                                    frameBusy.set(false)
                                }
                            }
                        } catch (error: Exception) {
                            lastError = "Screenshot processing failed: " + error.javaClass.simpleName + ": " + error.message
                            screenshotStatus = "processing failed"
                            frame?.recycle()
                            frameBusy.set(false)
                        }
                    }

                    override fun onFailure(errorCode: Int) {
                        screenshotStatus = "failed: Android screenshot error $errorCode"
                        lastError = screenshotStatus
                        frameBusy.set(false)
                    }
                    })
                } catch (error: Exception) {
                    // OEMs can reject screenshot requests transiently (rotation,
                    // display transition, or projection state). Never let that
                    // exception terminate the AccessibilityService process.
                    screenshotStatus = "request failed: ${error.javaClass.simpleName}: ${error.message}"
                    lastError = screenshotStatus
                    frameBusy.set(false)
                }
            }
            } catch (error: Throwable) {
                recordLifecycle("service loop exception", error)
                if (error is Error) throw error
                lastError = "Service loop recovered: ${error.javaClass.simpleName}: ${error.message}"
                lastActionStatus = "service loop recovered; waiting for next cycle"
            } finally {
                publishStatus()
                if (serviceConnected) mainHandler.postDelayed(this, 900L)
            }
        }
    }

    private fun analyzeFrame(bitmap: Bitmap): JSONObject? {
        // Keep the exact screenshot geometry used by the vision crop/coordinates.
        lastFrameWidth = bitmap.width
        lastFrameHeight = bitmap.height
        frameWidth = bitmap.width
        frameHeight = bitmap.height
        // No move is possible until all required model assets and tensor decoders exist.
        val state = vision.analyze(bitmap) ?: run {
            lastError = OnDeviceVision.lastError
            gameStateStatus = "vision rejected frame"
            return null
        }
        // Audio descriptors are diagnostic only until a validated card classifier is integrated.
        state.put("audio_observation", GameAudioCaptureService.snapshot())
        return try {
            val result = Python.getInstance()
                .getModule("royal_ai.android_runtime")
                .callAttr("analyze_state", state.toString())
                .toString()
            JSONObject(result)
        } catch (error: Exception) {
            lastError = "Python game-state analysis failed: ${error.javaClass.simpleName}: ${error.message}"
            gameStateStatus = "invalid"
            null
        }
    }


}