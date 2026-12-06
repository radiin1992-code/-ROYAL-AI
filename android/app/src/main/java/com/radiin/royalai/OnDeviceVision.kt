package com.radiin.royalai

import android.content.Context
import android.graphics.Bitmap
import org.json.JSONObject

/**
 * Fail-closed vision adapter.
 *
 * No validated detector weights are packaged yet. Until the model and its
 * output decoder are verified together, this adapter must return no command.
 */
class OnDeviceVision(private val context: Context) {
    fun analyze(frame: Bitmap): JSONObject? {
        val modelPresent = try {
            context.assets.open("royal_ai_detector.tflite").use { true }
        } catch (_: Exception) {
            false
        }
        if (!modelPresent) return null
        // Model metadata/output decoding is intentionally not guessed.
        return null
    }
}
