package com.radiin.royalai

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityServiceInfo
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Path
import android.hardware.HardwareBuffer
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.DisplayMetrics
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

class RoyalAccessibilityService : AccessibilityService() {
    companion object {
        @Volatile var running: Boolean = false
        private const val GAME_PACKAGE = "com.supercell.clashroyale"
        private const val BRIDGE = "http://127.0.0.1:8765"

        fun setAutomationEnabled(enabled: Boolean) {
            running = enabled
            Thread {
                try {
                    val endpoint = if (enabled) "/arm" else "/disarm"
                    val connection = (URL("$BRIDGE$endpoint").openConnection() as HttpURLConnection).apply {
                        requestMethod = "POST"
                        connectTimeout = 700
                        readTimeout = 700
                    }
                    connection.inputStream.close()
                    connection.disconnect()
                } catch (_: Exception) {
                    // The UI remains stopped if the local decision bridge is unavailable.
                    if (enabled) running = false
                }
            }.start()
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val busy = AtomicBoolean(false)
    private var lastPackage: String? = null

    override fun onServiceConnected() {
        super.onServiceConnected()
        serviceInfo = serviceInfo.apply {
            flags = flags or AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS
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
            if (running && Build.VERSION.SDK_INT >= 30 && activePackage == GAME_PACKAGE && busy.compareAndSet(false, true)) {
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
                                    val command = sendFrame(copy)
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

    private fun sendFrame(bitmap: Bitmap): JSONObject? {
        val bytes = ByteArrayOutputStream().use { out ->
            bitmap.compress(Bitmap.CompressFormat.JPEG, 82, out)
            out.toByteArray()
        }
        val connection = (URL("$BRIDGE/frame").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 1500
            readTimeout = 2500
            doOutput = true
            setRequestProperty("Content-Type", "image/jpeg")
            setFixedLengthStreamingMode(bytes.size)
        }
        return try {
            connection.outputStream.use { it.write(bytes) }
            val response = connection.inputStream.bufferedReader().use { it.readText() }
            JSONObject(response).optJSONObject("command")
        } catch (_: Exception) {
            null
        } finally {
            connection.disconnect()
        }
    }

    private fun performPlacement(command: JSONObject) {
        val slot = command.optInt("slot", -1)
        val targetX = command.optDouble("x", -1.0)
        val targetY = command.optDouble("y", -1.0)
        if (slot !in 0..3 || targetX !in 0.0..1.0 || targetY !in 0.0..1.0) return

        val metrics = DisplayMetrics()
        @Suppress("DEPRECATION")
        windowManager.defaultDisplay.getRealMetrics(metrics)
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
