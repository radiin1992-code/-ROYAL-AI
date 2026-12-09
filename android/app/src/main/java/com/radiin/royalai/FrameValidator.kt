package com.radiin.royalai

/** Immutable metadata validation for a captured match frame. Pixel/model analysis starts only after this gate. */
data class FrameSnapshot(
    val width: Int,
    val height: Int,
    val capturedAtElapsedMs: Long,
    val rotationDegrees: Int = 0
)

data class FrameValidationResult(val accepted: Boolean, val reason: String)

object FrameValidator {
    const val DEFAULT_MAX_AGE_MS = 750L

    fun validate(
        frame: FrameSnapshot,
        nowElapsedMs: Long,
        maxAgeMs: Long = DEFAULT_MAX_AGE_MS
    ): FrameValidationResult {
        if (frame.width < 500 || frame.height < 250 || frame.width <= frame.height)
            return FrameValidationResult(false, "invalid_landscape_dimensions")
        if (frame.rotationDegrees !in setOf(0, 90, 180, 270))
            return FrameValidationResult(false, "invalid_rotation")
        if (frame.capturedAtElapsedMs < 0L || nowElapsedMs < 0L)
            return FrameValidationResult(false, "invalid_monotonic_timestamp")
        if (maxAgeMs <= 0L)
            return FrameValidationResult(false, "invalid_max_age")
        if (frame.capturedAtElapsedMs > nowElapsedMs)
            return FrameValidationResult(false, "frame_from_future")
        if (nowElapsedMs - frame.capturedAtElapsedMs > maxAgeMs)
            return FrameValidationResult(false, "stale_frame")
        return FrameValidationResult(true, "accepted")
    }
}
