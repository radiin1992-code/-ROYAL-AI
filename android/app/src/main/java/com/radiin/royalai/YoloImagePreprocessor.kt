package com.radiin.royalai

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.min

data class LetterboxTransform(val scale: Float, val padX: Float, val padY: Float)
data class PreparedYoloImage(val bitmap: Bitmap, val transform: LetterboxTransform)

/**
 * Resizes screenshots to the model's fixed input while preserving aspect ratio,
 * pads with the detector's neutral gray, and converts RGB pixels to float32
 * NCHW/NHWC tensors. The caller owns and must recycle PreparedYoloImage.bitmap.
 */
class YoloImagePreprocessor {
    fun geometry(sourceWidth: Int, sourceHeight: Int, targetWidth: Int, targetHeight: Int): LetterboxTransform {
        require(sourceWidth > 0 && sourceHeight > 0 && targetWidth > 0 && targetHeight > 0)
        val scale = min(targetWidth.toFloat() / sourceWidth, targetHeight.toFloat() / sourceHeight)
        return LetterboxTransform(
            scale,
            (targetWidth - sourceWidth * scale) / 2f,
            (targetHeight - sourceHeight * scale) / 2f
        )
    }

    fun letterbox(source: Bitmap, targetWidth: Int, targetHeight: Int): PreparedYoloImage {
        require(!source.isRecycled && source.width > 0 && source.height > 0)
        val transform = geometry(source.width, source.height, targetWidth, targetHeight)
        val resizedWidth = (source.width * transform.scale).toInt().coerceAtLeast(1)
        val resizedHeight = (source.height * transform.scale).toInt().coerceAtLeast(1)
        val result = Bitmap.createBitmap(targetWidth, targetHeight, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(result)
        canvas.drawColor(Color.rgb(114, 114, 114))
        val scaled = Bitmap.createScaledBitmap(source, resizedWidth, resizedHeight, true)
        try {
            canvas.drawBitmap(scaled, transform.padX, transform.padY, Paint(Paint.FILTER_BITMAP_FLAG))
        } finally {
            if (scaled !== source) scaled.recycle()
        }
        return PreparedYoloImage(result, transform)
    }

    fun toTensor(bitmap: Bitmap, width: Int, height: Int, channelsFirst: Boolean): ByteBuffer {
        require(!bitmap.isRecycled && width > 0 && height > 0)
        val resized = if (bitmap.width == width && bitmap.height == height)
            bitmap else Bitmap.createScaledBitmap(bitmap, width, height, true)
        val pixels = IntArray(width * height)
        try {
            resized.getPixels(pixels, 0, width, 0, 0, width, height)
        } finally {
            if (resized !== bitmap) resized.recycle()
        }
        val buffer = ByteBuffer.allocateDirect(width * height * 3 * 4).order(ByteOrder.nativeOrder())
        if (channelsFirst) {
            for (channel in 0..2) for (pixel in pixels) {
                val value = when (channel) {
                    0 -> Color.red(pixel)
                    1 -> Color.green(pixel)
                    else -> Color.blue(pixel)
                }
                buffer.putFloat(value / 255f)
            }
        } else {
            for (pixel in pixels) {
                buffer.putFloat(Color.red(pixel) / 255f)
                buffer.putFloat(Color.green(pixel) / 255f)
                buffer.putFloat(Color.blue(pixel) / 255f)
            }
        }
        buffer.rewind()
        return buffer
    }
}
