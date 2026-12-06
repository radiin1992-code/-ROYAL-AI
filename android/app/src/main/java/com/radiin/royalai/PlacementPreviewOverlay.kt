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

/**
 * Non-interactive tactical preview drawn by the enabled accessibility service.
 * It never intercepts touches and is removed before the next capture cycle.
 */
class PlacementPreviewOverlay(private val service: AccessibilityService) {
    private val windowManager = service.getSystemService(WindowManager::class.java)
    private var view: MarkerView? = null

    fun show(x: Float, y: Float, label: String) {
        hide()
        val marker = MarkerView(service, x, y, label)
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
            title = "ROYAL AI placement preview"
        }
        try {
            windowManager.addView(marker, params)
            view = marker
        } catch (_: Exception) {
            view = null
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

    private class MarkerView(
        service: AccessibilityService,
        private val nx: Float,
        private val ny: Float,
        private val label: String
    ) : View(service) {
        private val density = resources.displayMetrics.density
        private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(80, 220, 255)
            style = Paint.Style.STROKE
            strokeWidth = 3.5f * density
        }
        private val cross = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            strokeWidth = 2f * density
        }
        private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = 0xD91B2733.toInt()
            style = Paint.Style.FILL
        }
        private val text = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = 13f * density
            typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.BOLD)
        }

        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            val cx = width * nx
            val cy = height * ny
            val radius = 21f * density
            canvas.drawCircle(cx, cy, radius, ring)
            canvas.drawCircle(cx, cy, 4f * density, ring)
            canvas.drawLine(cx - radius - 8f * density, cy, cx + radius + 8f * density, cy, cross)
            canvas.drawLine(cx, cy - radius - 8f * density, cx, cy + radius + 8f * density, cross)

            val caption = label.take(42)
            val pad = 9f * density
            val boxWidth = text.measureText(caption) + pad * 2
            val boxHeight = 30f * density
            val left = (cx - boxWidth / 2f).coerceIn(4f, width - boxWidth - 4f)
            val top = (cy - radius - boxHeight - 12f * density).coerceAtLeast(4f)
            canvas.drawRoundRect(RectF(left, top, left + boxWidth, top + boxHeight), 8f * density, 8f * density, fill)
            canvas.drawText(caption, left + pad, top + 20f * density, text)
        }
    }
}
