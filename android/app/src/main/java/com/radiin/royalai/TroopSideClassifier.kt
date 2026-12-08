package com.radiin.royalai

import android.graphics.Bitmap

/**
 * Estimates team ownership from the narrow health-bar strip immediately above
 * a troop box. Unknown/ambiguous colors return null; screen half is never used
 * as a fallback because troops can cross the river.
 */
object TroopSideClassifier {
    fun classify(frame: Bitmap, leftRatio: Float, topRatio: Float, rightRatio: Float, bottomRatio: Float): String? {
        if (frame.isRecycled || frame.width <= 0 || frame.height <= 0) return null
        if (listOf(leftRatio, topRatio, rightRatio, bottomRatio).any { !it.isFinite() }) return null
        if (leftRatio !in 0f..1f || topRatio !in 0f..1f ||
            rightRatio !in 0f..1f || bottomRatio !in 0f..1f ||
            rightRatio <= leftRatio || bottomRatio <= topRatio) return null
        val left = (leftRatio * frame.width).toInt().coerceIn(0, frame.width - 1)
        val right = (rightRatio * frame.width).toInt().coerceIn(left + 1, frame.width)
        val top = (topRatio * frame.height).toInt().coerceIn(1, frame.height - 1)
        val boxHeight = ((bottomRatio - topRatio) * frame.height).toInt().coerceAtLeast(12)
        val scanTop = (top - boxHeight * 0.22f).toInt().coerceAtLeast(0)
        val scanBottom = (top + boxHeight * 0.025f).toInt().coerceAtMost(frame.height - 1)
        if (right - left < 8 || scanBottom < scanTop) return null
        var red = 0
        var blue = 0
        val stepX = ((right - left) / 48).coerceAtLeast(1)
        val stepY = ((scanBottom - scanTop + 1) / 4).coerceAtLeast(1)
        for (y in scanTop..scanBottom step stepY) for (x in left until right step stepX) {
            val color = frame.getPixel(x, y)
            val r = (color ushr 16) and 0xff
            val g = (color ushr 8) and 0xff
            val b = color and 0xff
            if (r > 145 && r > g * 1.30f && r > b * 1.18f) red++
            if (b > 125 && b > r * 1.12f && b > g * 1.08f) blue++
        }
        if (red + blue < 3) return null
        return when {
            red >= blue * 1.8 && red >= 3 -> "red"
            blue >= red * 1.8 && blue >= 3 -> "blue"
            else -> null
        }
    }
}
