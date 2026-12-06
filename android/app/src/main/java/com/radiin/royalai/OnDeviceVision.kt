package com.radiin.royalai

import android.content.Context
import android.graphics.Bitmap
import org.json.JSONObject

/**
 * Fail-closed vision adapter.
 *
 * Both trained model artifacts and their matching decoders are required.
 * No valid all-card weights are packaged yet, so this adapter emits no state.
 */
class OnDeviceVision(private val context: Context) {
    fun analyze(frame: Bitmap): JSONObject? {
        val detectorPresent = assetExists("royal_ai_detector.tflite")
        val handClassifierPresent = assetExists("royal_ai_hand_classifier.tflite")
        if (!detectorPresent || !handClassifierPresent) return null
        // Model metadata and tensor decoders must be validated alongside the
        // actual trained weights. Unknown tensor layouts are never guessed.
        return null
    }

    private fun assetExists(name: String): Boolean {
        return try {
            context.assets.open(name).use { true }
        } catch (_: Exception) {
            false
        }
    }
}
