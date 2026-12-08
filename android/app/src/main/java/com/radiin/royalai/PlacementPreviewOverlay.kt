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
 * Non-interactive tactical HUD shown above Clash Royale.
 * It never intercepts touches; all game actions remain manual.
 */
class PlacementPreviewOverlay(private val service: AccessibilityService) {
    private val windowManager = service.getSystemService(WindowManager::class.java)
    private var view: HudView? = null

    fun show(x: Float, y: Float, label: String) {
        hide()
        val hud = HudView(service, x, y, label)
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

    private class HudView(
        service: AccessibilityService,
        private val nx: Float,
        private val ny: Float,
        private val recommendation: String
    ) : View(service) {
        private val density = resources.displayMetrics.density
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

            val maxWidth = panelWidth - pad * 2
            val lines = wrapText(recommendation, bodyPaint, maxWidth, 2)
            var lineY = top + 43f * density
            for (line in lines) {
                canvas.drawText(line, left + pad, lineY, bodyPaint)
                lineY += 15f * density
            }
            canvas.drawText("SUGGESTION ONLY  •  PLAY MANUALLY", left + pad, top + 73f * density, notePaint)

            val cx = (width * nx).coerceIn(30f * density, width - 30f * density)
            val cy = (height * ny).coerceIn(90f * density, height - 90f * density)
            val radius = 27f * density
            canvas.drawCircle(cx, cy, radius, ring)
            canvas.drawCircle(cx, cy, 6f * density, center)
            canvas.drawLine(cx - radius - 7f * density, cy, cx + radius + 7f * density, cy, cross)
            canvas.drawLine(cx, cy - radius - 7f * density, cx, cy + radius + 7f * density, cross)
        }

        private fun wrapText(value: String, paint: Paint, maxWidth: Float, maxLines: Int): List<String> {
            val words = value.replace('\n', ' ').split(Regex("\\s+")).filter { it.isNotBlank() }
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
            if (result.size == maxLines && result.last().length > 3) {
                val last = result.last()
                if (paint.measureText(last) > maxWidth) {
                    result[result.lastIndex] = last.take((last.length * 0.75f).coerceAtLeast(3f).toInt()) + "…"
                }
            }
            return result
        }
    }
}
