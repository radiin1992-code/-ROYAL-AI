package com.radiin.royalai

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityServiceInfo
import android.graphics.Bitmap
import android.graphics.Path
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.Display
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.accessibilityservice.GestureDescription
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

class RoyalAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var running: Boolean = false
        private const val GAME_PACKAGE = "com.supercell.clashroyale"

        fun setAutomationEnabled(enabled: Boolean) {
            running = enabled
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val busy = AtomicBoolean(false)
    private var lastPackage: String? = null
    private var pythonReady = false

    override fun onServiceConnected() {
        super.onServiceConnected()
        serviceInfo = serviceInfo.apply {
            flags = flags or AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS
        }
        worker.execute {
            try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                Python.getInstance().getModule("royal_ai.android_runtime")
                    .callAttr("health_check")
                pythonReady = true
            } catch (_: Exception) {
                pythonReady = false
            }
        }
        handler.post(loop)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        lastPackage = event?.packageName?.toString()
    }

    override fun onInterrupt() {
        running = false
    }

    override fun onDestroy() {
        running = false
        handler.removeCallbacksAndMessages(null)
        worker.shutdownNow()
        super.onDestroy()
    }

    private val loop = object : Runnable {
        override fun run() {
            val activePackage = rootInActiveWindow?.packageName?.toString() ?: lastPackage
            if (running && pythonReady && Build.VERSION.SDK_INT >= 30 &&
                activePackage == GAME_PACKAGE && busy.compareAndSet(false, true)) {
                takeScreenshot(Display.DEFAULT_DISPLAY, worker, object : TakeScreenshotCallback {
                    override fun onSuccess(screenshot: ScreenshotResult) {
                        try {
                            val hardwareBuffer = screenshot.hardwareBuffer
                            val bitmap = try {
                                Bitmap.wrapHardwareBuffer(hardwareBuffer, screenshot.colorSpace)
                            } finally {
                                hardwareBuffer.close()
                            }
                            if (bitmap == null) {
                                busy.set(false)
                                return
                            }
                            val copy = bitmap.copy(Bitmap.Config.ARGB_8888, false)
                            worker.execute {
                                try {
                                    val command = analyzeFrame(copy)
                                    val currentPackage = rootInActiveWindow?.packageName?.toString() ?: lastPackage
                                    if (command != null && running && currentPackage == GAME_PACKAGE) {
                                        performPlacement(command)
                                    }
                                } finally {
                                    copy.recycle()
                                    busy.set(false)
                                }
                            }
                        } catch (_: Exception) {
                            busy.set(false)
                        }
                    }

                    override fun onFailure(errorCode: Int) {
                        busy.set(false)
                    }
                })
            }
            handler.postDelayed(this, 1200)
        }
    }

    private fun analyzeFrame(bitmap: Bitmap): JSONObject? {
        // The on-device detector is deliberately fail-closed until a validated
        // model is packaged. The embedded Python strategy is already available.
        val detector = OnDeviceVision(applicationContext)
        val state = detector.analyze(bitmap) ?: return null
        return try {
            val result = Python.getInstance()
                .getModule("royal_ai.android_runtime")
                .callAttr("analyze_state", state.toString())
                .toString()
            val response = JSONObject(result)
            response.optJSONObject("command")
        } catch (_: Exception) {
            null
        }
    }

    private fun performPlacement(command: JSONObject) {
        val slot = command.optInt("slot", -1)
        val targetX = command.optDouble("x", -1.0)
        val targetY = command.optDouble("y", -1.0)
        if (slot !in 0..3 || targetX !in 0.0..1.0 || targetY !in 0.0..1.0) return

        val metrics = android.util.DisplayMetrics()
        val wm = getSystemService(WINDOW_SERVICE) as WindowManager
        @Suppress("DEPRECATION")
        wm.defaultDisplay.getRealMetrics(metrics)
        val startX = metrics.widthPixels * ((slot + 0.5f) / 4f)
        val startY = metrics.heightPixels * 0.91f
        val endX = metrics.widthPixels * targetX.toFloat()
        val endY = metrics.heightPixels * targetY.toFloat()

        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 80, 260))
            .build()
        dispatchGesture(gesture, null, null)
    }
}
