package com.radiin.royalai

import android.accessibilityservice.AccessibilityService
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.PixelFormat
import android.view.Gravity
import android.view.View
import android.view.WindowManager

/** Live diagnostic HUD; it is non-touchable and never blocks the game. */
class PlacementPreviewOverlay(private val service: AccessibilityService) {
    private val windowManager = service.getSystemService(WindowManager::class.java)
    private var view: HudView? = null
    @Volatile var lastError: String = "not attached"
        private set

    /** Always show a status panel while the game is foreground, even before vision is ready. */
    fun showStatus(label: String) {
        val current = view
        if (current != null) {
            current.updateLabel(label)
            return
        }
        attach(HudView(service, label))
    }

    /** Update the same HUD with a recommendation marker, without tearing down the window. */
    fun show(x: Float, y: Float, label: String) {
        val current = view
        if (current != null) {
            current.updateRecommendation(x, y, label)
            return
        }
        attach(HudView(service, label).apply { updateRecommendation(x, y, label) })
    }

    private fun attach(hud: HudView) {
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            title = "ROYAL AI live tactical HUD"
        }
        try {
            windowManager.addView(hud, params)
            view = hud
            lastError = "none"
        } catch (error: Exception) {
            view = null
            lastError = "HUD attach failed: ${error.javaClass.simpleName}: ${error.message ?: "no details"}"
        }
    }

    fun hide() {
        val current = view ?: return
        try {
            windowManager.removeView(current)
        } catch (_: Exception) {
        } finally {
            view = null
        }
    }

    private class HudView(service: AccessibilityService, label: String) : View(service) {
        private val density = resources.displayMetrics.density
        @Volatile private var message: String = label
        @Volatile private var markerVisible = false
        @Volatile private var nx = 0.5f
        @Volatile private var ny = 0.5f
        private val panel = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = 0xE8172438.toInt()
            style = Paint.Style.FILL
        }
        private val panelBorder = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(67, 166, 255)
            style = Paint.Style.STROKE
            strokeWidth = 1.4f * density
        }
        private val titlePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(115, 205, 255)
            textSize = 13f * density
            typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.BOLD)
        }
        private val bodyPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = 12f * density
            typeface = android.graphics.Typeface.create("sans-serif", android.graphics.Typeface.NORMAL)
        }
        private val notePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(255, 215, 90)
            textSize = 10f * density
            typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.BOLD)
        }
        private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(255, 214, 0)
            style = Paint.Style.STROKE
            strokeWidth = 5f * density
        }
        private val cross = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            strokeWidth = 2.5f * density
        }
        private val center = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(255, 214, 0)
            style = Paint.Style.FILL
        }

        fun updateLabel(label: String) {
            message = label
            postInvalidate()
        }

        fun updateRecommendation(x: Float, y: Float, label: String) {
            nx = x.coerceIn(0.03f, 0.97f)
            ny = y.coerceIn(0.12f, 0.82f)
            markerVisible = true
            message = label
            postInvalidate()
        }

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            val pad = 12f * density
            val left = 12f * density
            val top = 14f * density
            val panelWidth = (width - 24f * density).coerceAtLeast(180f * density)
            val panelHeight = 82f * density
            val bounds = RectF(left, top, left + panelWidth, top + panelHeight)
            canvas.drawRoundRect(bounds, 12f * density, 12f * density, panel)
            canvas.drawRoundRect(bounds, 12f * density, 12f * density, panelBorder)
            canvas.drawText("ROYAL AI  •  LIVE TACTICAL HUD", left + pad, top + 21f * density, titlePaint)
            val lines = wrapText(message, bodyPaint, panelWidth - pad * 2, 2)
            var lineY = top + 43f * density
            for (line in lines) {
                canvas.drawText(line, left + pad, lineY, bodyPaint)
                lineY += 15f * density
            }
            canvas.drawText("LIVE STATUS  •  GAME TOUCHES NOT BLOCKED", left + pad, top + 73f * density, notePaint)

            if (markerVisible) {
                val cx = (width * nx).coerceIn(30f * density, width - 30f * density)
                val cy = (height * ny).coerceIn(90f * density, height - 90f * density)
                val radius = 27f * density
                canvas.drawCircle(cx, cy, radius, ring)
                canvas.drawCircle(cx, cy, 6f * density, center)
                canvas.drawLine(cx - radius - 7f * density, cy, cx + radius + 7f * density, cy, cross)
                canvas.drawLine(cx, cy - radius - 7f * density, cx, cy + radius + 7f * density, cross)
            }
        }

        private fun wrapText(value: String, paint: Paint, maxWidth: Float, maxLines: Int): List<String> {
            val words = value.replace('\\n', ' ').split(Regex("\\\\s+")).filter { it.isNotBlank() }
            val result = ArrayList<String>()
            var current = ""
            for (word in words) {
                val candidate = if (current.isEmpty()) word else "$current $word"
                if (paint.measureText(candidate) <= maxWidth) {
                    current = candidate
                } else {
                    if (current.isNotEmpty()) result.add(current)
                    current = word
                    if (result.size >= maxLines) break
                }
            }
            if (result.size < maxLines && current.isNotEmpty()) result.add(current)
            return result
        }
    }
}
