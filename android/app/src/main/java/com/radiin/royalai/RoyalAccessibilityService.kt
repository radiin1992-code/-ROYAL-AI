package com.radiin.royalai

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.Intent
import android.accessibilityservice.AccessibilityServiceInfo
import android.accessibilityservice.GestureDescription
import android.graphics.Bitmap
import android.graphics.Path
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
        @Volatile var modelValidationStatus: String = "not started"
        @Volatile var frameWidth: Int = 0
        @Volatile var frameHeight: Int = 0
        @Volatile var screenshotStatus: String = "not started"
        @Volatile var currentForegroundPackage: String = "unknown"
        @Volatile var lastInferenceAtMs: Long = 0L
        @Volatile var detectionCount: Int = 0
        @Volatile var towerDetectionCount: Int = 0
        @Volatile var handRecognitionStatus: String = "unknown"
        @Volatile var gameStateStatus: String = "unknown"
        @Volatile var lastDecision: String = "none"
        @Volatile var lastActionStatus: String = "not attempted"
        @Volatile var lastLatencyMs: Long = 0L
        @Volatile var lastError: String = "none"
        private const val GAME_PACKAGE = "com.supercell.clashroyale"
        @Volatile private var crashHandlerInstalled: Boolean = false

        fun setAutomationEnabled(enabled: Boolean) {
            running = enabled
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val frameBusy = AtomicBoolean(false)
    private val gestureBusy = AtomicBoolean(false)
    private val placementScheduled = AtomicBoolean(false)
    private val previewDelegate = lazy(LazyThreadSafetyMode.NONE) { PlacementPreviewOverlay(this) }
    private val preview by previewDelegate
    private val pythonStartRequested = AtomicBoolean(false)
    private val modelValidationRequested = AtomicBoolean(false)
    @Volatile private var modelAssetsReady = false

    private fun hidePreviewIfInitialized() {
        if (!previewDelegate.isInitialized()) return
        runCatching { preview.hide() }.onFailure { error ->
            lastError = "Preview cleanup failed: ${error.javaClass.simpleName}: ${error.message}"
        }
    }
    @Volatile private var lastPackage: String? = null
    @Volatile private var lastPackageEventAtMs: Long = 0L
    @Volatile private var pythonReady = false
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
    @Volatile private var pendingBeforeHand: List<String?> = emptyList()
    @Volatile private var pendingSelectionConfirmed: Boolean? = null
    @Volatile private var pendingArenaGestureDispatched: Boolean = false
    private val visionDelegate = lazy(LazyThreadSafetyMode.NONE) { OnDeviceVision(applicationContext) }
    private val vision by visionDelegate


    override fun onCreate() {
        super.onCreate()
        installCrashRecorder()
        recordLifecycle("onCreate")
    }

    private fun recordLifecycle(stage: String, error: Throwable? = null) {
        try {
            synchronized(RoyalAccessibilityService::class.java) {
                val name = "royal_ai_accessibility_lifecycle.txt"
                if (getFileStreamPath(name).length() > 24000L) deleteFile(name)
                val mode = if (getFileStreamPath(name).exists()) MODE_APPEND else MODE_PRIVATE
                openFileOutput(name, mode).bufferedWriter().use { out ->
                    out.append("${System.currentTimeMillis()} | ${Thread.currentThread().name} | ${stage}")
                    if (error != null) out.append(" | ${error.javaClass.name}: ${error.message}")
                    out.newLine()
                    error?.stackTrace?.take(10)?.forEach { frame -> out.append("    at ").append(frame.toString()).newLine() }
                }
            }
        } catch (_: Throwable) { }
    }

    private fun installCrashRecorder() {
        if (crashHandlerInstalled) return
        synchronized(RoyalAccessibilityService::class.java) {
            if (crashHandlerInstalled) return
            val previous = Thread.getDefaultUncaughtExceptionHandler()
            val appContext = applicationContext
            Thread.setDefaultUncaughtExceptionHandler { thread, error ->
                try {
                    appContext.openFileOutput("royal_ai_accessibility_crash.txt", Context.MODE_PRIVATE).bufferedWriter().use { out ->
                        out.appendLine("Thread: ${thread.name}")
                        out.appendLine("Time: ${System.currentTimeMillis()}")
                        out.appendLine(error.stackTraceToString())
                    }
                    appContext.openFileOutput("royal_ai_accessibility_lifecycle.txt", Context.MODE_APPEND).bufferedWriter().use { out ->
                        out.appendLine("${System.currentTimeMillis()} | ${thread.name} | UNCAUGHT ${error.javaClass.name}: ${error.message}")
                    }
                } catch (_: Throwable) { }
                previous?.uncaughtException(thread, error)
            }
            crashHandlerInstalled = true
        }
    }

    override fun onServiceConnected() {
        recordLifecycle("onServiceConnected: entered")
        try {
        super.onServiceConnected()
        serviceConnected = true
        // Keep Android's Accessibility binding lightweight. Python and the
        // vision models are initialized only after the user explicitly starts AI.
        pythonReady = false
        pythonStartRequested.set(false)
        modelValidationRequested.set(false)
        modelAssetsReady = false
        modelValidationStatus = "not started"
        pythonRuntimeStatus = "not started"
        serviceInfo = serviceInfo.apply {
            flags = flags or AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS
        }
        mainHandler.post(loop)
        recordLifecycle("onServiceConnected: completed")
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
                if (observedPackage != packageName) {
                    lastPackage = observedPackage
                    lastPackageEventAtMs = SystemClock.elapsedRealtime()
                }
            }
            currentForegroundPackage = lastPackage ?: "unknown"
        } catch (error: Throwable) {
            lastError = "Accessibility event recovered: ${error.javaClass.simpleName}: ${error.message}"
            recordLifecycle("onAccessibilityEvent: recovered", error)
        }
    }

    override fun onInterrupt() {
        recordLifecycle("onInterrupt")
        running = false
        gestureBusy.set(false)
        mainHandler.post { hidePreviewIfInitialized() }
    }

    override fun onUnbind(intent: Intent?): Boolean {
        recordLifecycle("onUnbind")
        serviceConnected = false
        running = false
        gestureBusy.set(false)
        mainHandler.removeCallbacksAndMessages(null)
        hidePreviewIfInitialized()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        recordLifecycle("onDestroy: entered")
        serviceConnected = false
        pythonReady = false
        pythonStartRequested.set(false)
        modelValidationRequested.set(false)
        modelAssetsReady = false
        modelValidationStatus = "not started"
        pythonRuntimeStatus = "stopped"
        running = false
        mainHandler.removeCallbacksAndMessages(null)
        hidePreviewIfInitialized()
        worker.shutdownNow()
        if (visionDelegate.isInitialized()) {
            try { vision.close() } catch (error: Throwable) { recordLifecycle("vision close failed", error) }
        }
        super.onDestroy()
        recordLifecycle("onDestroy: completed")
    }

    private fun isGameForeground(): Boolean {
        val rootPackage = rootInActiveWindow?.packageName?.toString()
        val eventAgeMs = SystemClock.elapsedRealtime() - lastPackageEventAtMs
        val foreground = rootPackage ?: lastPackage.takeIf {
            eventAgeMs in 0L..ForegroundGuard.MAX_EVENT_AGE_MS
        }
        currentForegroundPackage = foreground ?: "unknown"
        return ForegroundGuard.isGameForeground(
            rootPackage = rootPackage,
            lastEventPackage = lastPackage,
            lastEventAgeMs = eventAgeMs,
            gamePackage = GAME_PACKAGE
        )
    }

    private val loop = object : Runnable {
        override fun run() {
            val pendingNow = pendingCard
            if (running && pendingNow != null &&
                SystemClock.elapsedRealtime() - pendingAtMs > 5000L) {
                // A failed screenshot/OCR frame must not leave the gesture lock
                // held forever. Release it even when no valid state reaches the
                // normal hand-transition timeout path.
                clearPendingGesture(pendingNow)
            }
            if (!running) {
                pendingCard = null
                pendingSlot = -1
                blockedCard = null
                blockedSlot = -1
                blockedUntilMs = 0L
                blockedAttempts = 0
                pendingBeforeHand = emptyList()
                pendingSelectionConfirmed = null
                pendingArenaGestureDispatched = false
                gestureBusy.set(false)
                placementScheduled.set(false)
                hidePreviewIfInitialized()
            }
            if (running && !pythonReady && pythonStartRequested.compareAndSet(false, true)) {
                pythonRuntimeStatus = "starting"
                worker.execute {
                    try {
                        if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                        Python.getInstance().getModule("royal_ai.android_runtime").callAttr("health_check")
                        pythonReady = true
                        pythonRuntimeStatus = "ready"
                        lastError = "none"
                    } catch (error: Throwable) {
                        pythonReady = false
                        pythonRuntimeStatus = "failed: ${error.javaClass.simpleName}: ${error.message}"
                        lastError = "Python runtime startup failed: ${error.javaClass.simpleName}: ${error.message}"
                    }
                }
            }
            if (running && pythonReady && !modelAssetsReady &&
                modelValidationRequested.compareAndSet(false, true)) {
                modelValidationStatus = "checking"
                worker.execute {
                    modelAssetsReady = try {
                        OnDeviceVision.hasRequiredAssets(applicationContext).also { valid ->
                            modelValidationStatus = if (valid) "ready" else "failed"
                            if (!valid) lastError = OnDeviceVision.lastError
                        }
                    } catch (error: Throwable) {
                        modelValidationStatus = "failed"
                        lastError = "Model validation failed: ${error.javaClass.simpleName}: ${error.message}"
                        false
                    }
                    if (!modelAssetsReady) {
                        running = false
                        lastActionStatus = "blocked: model validation failed; no live actions allowed"
                    }
                }
            }
            if (running && modelValidationStatus == "failed") lastError = OnDeviceVision.lastError
            if (running && modelAssetsReady &&
                pythonReady && Build.VERSION.SDK_INT >= 30 &&
                isGameForeground() && frameBusy.compareAndSet(false, true)) {
                takeScreenshot(Display.DEFAULT_DISPLAY, worker, object : TakeScreenshotCallback {
                    override fun onSuccess(screenshot: ScreenshotResult) {
                        screenshotStatus = "captured"
                        val capturedAtElapsedMs = SystemClock.elapsedRealtime()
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
                                try {
                                    val startedAt = SystemClock.elapsedRealtime()
                                    val state = analyzeFrame(copy, capturedAtElapsedMs)
                                    lastLatencyMs = SystemClock.elapsedRealtime() - startedAt
                                    if (state != null) {
                                        lastInferenceAtMs = System.currentTimeMillis()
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
                                    if (state != null) {
                                        mainHandler.post {
                                            if (!running || !isGameForeground()) return@post
                                            val now = SystemClock.elapsedRealtime()
                                            val slots = state.optJSONArray("hand_slots")
                                            val pending = pendingCard
                                            if (pending != null) {
                                                val afterHand = slots?.let { hand ->
                                                    (0 until hand.length()).map { index ->
                                                        if (hand.isNull(index)) null else hand.optString(index)
                                                    }
                                                } ?: emptyList()
                                                val verification = PostActionVerifier.verify(
                                                    PlacementEvidence(
                                                        gestureDispatched = pendingArenaGestureDispatched,
                                                        selectedCardBeforeDrop = pendingSelectionConfirmed,
                                                        expectedCard = pending,
                                                        beforeHand = pendingBeforeHand,
                                                        afterHand = afterHand,
                                                        observationAgeMs = (now - state.optLong("frame_captured_at_elapsed_ms", now)).coerceAtLeast(0L)
                                                    )
                                                )
                                                when (verification.status) {
                                                    PlacementVerification.Status.CONFIRMED ->
                                                        lastActionStatus = "game card consumption confirmed: ${verification.reason}"
                                                    PlacementVerification.Status.REJECTED ->
                                                        lastActionStatus = "game rejected/unconfirmed placement: ${verification.reason}"
                                                    PlacementVerification.Status.UNKNOWN ->
                                                        lastActionStatus = "placement result unknown: ${verification.reason}"
                                                }
                                                val sameSlotStillHasCard = slots != null &&
                                                    pendingSlot in 0 until slots.length() &&
                                                    slots.optString(pendingSlot) == pending
                                                if (verification.status != PlacementVerification.Status.CONFIRMED &&
                                                    sameSlotStillHasCard && now - pendingAtMs < 3200L) return@post
                                                if (verification.status != PlacementVerification.Status.CONFIRMED &&
                                                    sameSlotStillHasCard) {
                                                    blockedAttempts = PlacementRetryGuard.nextAttempt(
                                                        pending, pendingSlot, blockedCard, blockedSlot, blockedAttempts
                                                    )
                                                    blockedCard = pending
                                                    blockedSlot = pendingSlot
                                                    blockedUntilMs = now + 2400L
                                                }
                                                pendingCard = null
                                                pendingSlot = -1
                                                pendingBeforeHand = emptyList()
                                                pendingSelectionConfirmed = null
                                                pendingArenaGestureDispatched = false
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
                                                pendingBeforeHand = slots?.let { hand -> (0 until hand.length()).map { index -> if (hand.isNull(index)) null else hand.optString(index) } } ?: emptyList()
                                                pendingSelectionConfirmed = null
                                                pendingArenaGestureDispatched = false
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
                                                    preview.show(x, y, "AI • $card • $lane • $zone • $enemySummary")
                                                    // Give the player a short visual preview before the
                                                    // guarded gesture. The overlay is non-touchable.
                                                    mainHandler.postDelayed({
                                                        preview.hide()
                                                        try {
                                                            if (running && isGameForeground() && pendingCard == null &&
                                                                System.currentTimeMillis() < commandExpiry) {
                                                                performPlacement(command)
                                                            } else {
                                                                lastActionStatus = "blocked: command expired before gesture dispatch"
                                                            }
                                                        } finally {
                                                            placementScheduled.set(false)
                                                        }
                                                    }, 420L)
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
            }
            mainHandler.postDelayed(this, 900)
        }
    }

    private fun analyzeFrame(bitmap: Bitmap, capturedAtElapsedMs: Long): JSONObject? {
        val frameValidation = FrameValidator.validate(
            FrameSnapshot(bitmap.width, bitmap.height, capturedAtElapsedMs, rotationDegrees = 0),
            SystemClock.elapsedRealtime()
        )
        if (!frameValidation.accepted) {
            lastError = "Frame rejected: ${frameValidation.reason}"
            gameStateStatus = "frame rejected"
            return null
        }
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
        state.put("frame_captured_at_elapsed_ms", capturedAtElapsedMs)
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

    private fun dispatchTap(
        x: Float,
        y: Float,
        onCompleted: () -> Unit,
        onCancelled: () -> Unit
    ): Boolean {
        val path = Path().apply {
            moveTo(x, y)
            lineTo(x + 1f, y + 1f)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 85))
            .build()
        return dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) = onCompleted()
            override fun onCancelled(gestureDescription: GestureDescription?) = onCancelled()
        }, mainHandler)
    }

    /** Dispatch a validated card drag on Android's main thread only. */
    private fun performPlacement(command: JSONObject) {
        if (!running || !isGameForeground() || !gestureBusy.compareAndSet(false, true)) return

        val validation = PlacementCommandValidator.validate(
            card = command.optString("card", ""),
            slot = command.optInt("slot", -1),
            x = command.optDouble("x", Double.NaN),
            y = command.optDouble("y", Double.NaN),
            expiresAtMs = command.optLong("expires_at_ms", 0L),
            nowMs = System.currentTimeMillis()
        )
        val validated = validation.command
        if (validated == null) {
            lastActionStatus = "blocked: ${validation.reason}"
            gestureBusy.set(false)
            return
        }
        val slot = validated.slot
        val card = validated.card
        val x = validated.x.toDouble()
        val y = validated.y.toDouble()
        val expiresAtMs = validated.expiresAtMs

        try {
            val basicMode = command.optBoolean("basic_mode", false)
            val frameWidth = lastFrameWidth
            val frameHeight = lastFrameHeight
            // AccessibilityService resources may not reflect the game's current
            // display rotation. Vision moves therefore use the exact landscape
            // screenshot dimensions for both card and arena coordinates.
            val width: Float
            val height: Float
            if (basicMode) {
                val metrics = resources.displayMetrics
                width = metrics.widthPixels.toFloat()
                height = metrics.heightPixels.toFloat()
            } else {
                if (!ScreenGeometry.isValidLandscape(frameWidth, frameHeight)) {
                    gestureBusy.set(false)
                    return
                }
                width = frameWidth.toFloat()
                height = frameHeight.toFloat()
            }
            if (width <= 0f || height <= 0f) {
                gestureBusy.set(false)
                return
            }
            val touchPlan = CardPlacementTouchPlanner.create(
                validated,
                width.toInt(),
                height.toInt()
            )
            if (touchPlan == null) {
                lastActionStatus = "blocked: touch planner rejected screenshot geometry or target"
                gestureBusy.set(false)
                return
            }
            val startX = touchPlan.selectX
            val startY = touchPlan.selectY
            val endX = touchPlan.placeX
            val endY = touchPlan.placeY
            // Use the game's native tap-card, then tap-arena interaction.
            // A long drag can be accepted by Android while the game misses the
            // card-selection edge; two explicit taps make selection deterministic.
            pendingCard = card
            pendingSlot = slot
            pendingAtMs = SystemClock.elapsedRealtime()

            // The hand detector is not reliable enough to gate a live move:
            // a valid selected card can disappear from its crop while lifted.
            // The strategy already validated the exact card, slot and elixir.
            // Use the game's native two-tap flow after Android confirms the
            // selection tap was dispatched, rather than silently aborting.
            val selected = dispatchTap(startX, startY, onCompleted = {
                lastActionStatus = "card-selection gesture dispatched; awaiting visual verification"
                // Android accepting the tap is not proof that Clash Royale
                // selected the card. Capture a fresh frame and require visual
                // confirmation before sending the arena tap.
                mainHandler.postDelayed({
                    verifyCardSelection(
                        card, slot, startX, startY, endX, endY, expiresAtMs, attempt = 0
                    )
                }, 180L)
            }, onCancelled = {
                clearPendingGesture(card)
            })
            if (!selected) clearPendingGesture(card)
        } catch (error: Exception) {
            lastError = "Gesture dispatch failed: " + error.javaClass.simpleName + ": " + error.message
            clearPendingGesture(card)
        }
    }

    /**
     * Do not place until a fresh screenshot confirms that the intended card
     * has visibly lifted from its hand slot. One re-tap is allowed on a clear
     * negative result; an unknown result aborts the move.
     */
    private fun verifyCardSelection(
        card: String,
        slot: Int,
        startX: Float,
        startY: Float,
        endX: Float,
        endY: Float,
        expiresAtMs: Long,
        attempt: Int
    ) {
        if (System.currentTimeMillis() >= expiresAtMs) {
            lastActionStatus = "blocked: placement command expired during selection verification"
            clearPendingGesture(card)
            return
        }
        if (!running || !isGameForeground() || pendingCard != card) {
            clearPendingGesture(card)
            return
        }
        takeScreenshot(Display.DEFAULT_DISPLAY, worker, object : TakeScreenshotCallback {
            override fun onSuccess(screenshot: ScreenshotResult) {
                var frame: Bitmap? = null
                val selected = try {
                    val buffer = screenshot.hardwareBuffer
                    try {
                        frame = Bitmap.wrapHardwareBuffer(buffer, screenshot.colorSpace)
                            ?.copy(Bitmap.Config.ARGB_8888, false)
                    } finally {
                        buffer.close()
                    }
                    frame?.let { vision.isCardSelected(it, slot, card) }
                } catch (error: Exception) {
                    lastError = "Selection screenshot failed: " + error.javaClass.simpleName + ": " + error.message
                    null
                } finally {
                    frame?.recycle()
                }
                mainHandler.post {
                    if (!running || !isGameForeground() || pendingCard != card) {
                        clearPendingGesture(card)
                    } else if (System.currentTimeMillis() >= expiresAtMs) {
                        lastActionStatus = "blocked: placement command expired before arena tap"
                        clearPendingGesture(card)
                    } else if (selected == true) {
                        pendingSelectionConfirmed = true
                        lastActionStatus = "card selection visually confirmed; arena tap pending"
                        val placed = dispatchTap(endX, endY, onCompleted = {
                            pendingArenaGestureDispatched = true
                            lastGestureAtMs = SystemClock.elapsedRealtime()
                            lastActionStatus = "arena gesture callback completed; awaiting evidence-based game verification"
                            gestureBusy.set(false)
                        }, onCancelled = {
                            clearPendingGesture(card)
                        })
                        if (!placed) clearPendingGesture(card)
                    } else if (selected == false && attempt == 0) {
                        val retried = dispatchTap(startX, startY, onCompleted = {
                            mainHandler.postDelayed({
                                verifyCardSelection(
                                    card, slot, startX, startY, endX, endY, expiresAtMs, attempt = 1
                                )
                            }, 180L)
                        }, onCancelled = {
                            clearPendingGesture(card)
                        })
                        if (!retried) clearPendingGesture(card)
                    } else {
                        clearPendingGesture(card)
                    }
                }
            }

            override fun onFailure(errorCode: Int) {
                mainHandler.post { clearPendingGesture(card) }
            }
        })
    }

    private fun clearPendingGesture(card: String) {
        if (pendingCard == card) {
            blockedAttempts = PlacementRetryGuard.nextAttempt(
                card, pendingSlot, blockedCard, blockedSlot, blockedAttempts
            )
            blockedCard = card
            blockedSlot = pendingSlot
            blockedUntilMs = SystemClock.elapsedRealtime() + 2400L
            lastActionStatus = "unconfirmed/aborted; bounded retry cooldown active"
            pendingCard = null
            pendingSlot = -1
            pendingBeforeHand = emptyList()
            pendingSelectionConfirmed = null
            pendingArenaGestureDispatched = false
        }
        gestureBusy.set(false)
    }
}
