package com.radiin.royalai

import android.graphics.Bitmap
import android.graphics.Color
import kotlin.math.round

/**
 * Reads the player's elixir meter from a landscape gameplay frame.
 *
 * Coordinates and color thresholds are a provisional screen-layout heuristic,
 * not a calibrated model. The caller must treat null as UNKNOWN and must not
 * turn it into zero elixir or authorize a move from this value alone.
 */
data class ElixirReading(
    val value: Int?,
    val filledPixelRatio: Float?,
    val sampledPixels: Int,
    val status: String
)

class ElixirMeterReader(
    private val minWidth: Int = 700,
    private val minHeight: Int = 350,
    private val yRatio: Float = 0.981f,
    private val xStartRatio: Float = 0.285f,
    private val xEndRatio: Float = 0.955f
) {
    fun read(frame: Bitmap): ElixirReading {
        if (frame.isRecycled) return ElixirReading(null, null, 0, "recycled_frame")
        return readPixels(frame.width, frame.height) { x, y -> frame.getPixel(x, y) }
    }

    /** Pure pixel-source entry point, allowing deterministic tests without Android Bitmap. */
    fun readPixels(width: Int, height: Int, pixelAt: (Int, Int) -> Int): ElixirReading {
        if (width < minWidth || height < minHeight || width <= height) {
            return ElixirReading(null, null, 0, "unsupported_frame_geometry")
        }
        val y = (height * yRatio).toInt().coerceIn(2, height - 3)
        val x0 = (width * xStartRatio).toInt().coerceIn(0, width - 1)
        val x1 = (width * xEndRatio).toInt().coerceIn(x0 + 1, width)
        var valid = 0
        var filled = 0
        for (x in x0 until x1 step 2) {
            for (dy in -2..2 step 2) {
                val color = pixelAt(x, y + dy)
                val red = Color.red(color)
                val green = Color.green(color)
                val blue = Color.blue(color)
                if (blue > 65 && green < 150) {
                    valid++
                    if (red > 145 && blue > 105 &&
                        red > green * 1.25f && blue > green * 1.15f) filled++
                }
            }
        }
        if (valid < 80) return ElixirReading(null, null, valid, "insufficient_bar_pixels")
        val ratio = filled.toFloat() / valid.toFloat()
        if (!ratio.isFinite() || ratio !in 0f..1f) {
            return ElixirReading(null, null, valid, "invalid_fill_ratio")
        }
        val value = round(ratio * 10f).toInt().coerceIn(0, 10)
        return ElixirReading(value, ratio, valid, "heuristic_reading")
    }
}
