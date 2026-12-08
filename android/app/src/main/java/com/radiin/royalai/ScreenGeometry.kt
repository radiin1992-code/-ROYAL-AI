package com.radiin.royalai

/** Shared normalized-screen geometry for portrait and landscape Clash Royale screenshots. */
object ScreenGeometry {
    data class Point(val x: Float, val y: Float)

    private val handCenters = floatArrayOf(0.311f, 0.498f, 0.687f, 0.875f)

    /** Clash Royale battle UI and all calibrated hand/arena regions are landscape-only. */
    fun isValidFrame(width: Int, height: Int): Boolean =
        width >= 500 && height >= 250 && width > height

    fun cardCenter(width: Int, height: Int, slot: Int): Point? {
        if (!isValidFrame(width, height) || slot !in handCenters.indices) return null
        return Point(width * handCenters[slot], height * 0.91f)
    }

    fun arenaTarget(width: Int, height: Int, normalizedX: Float, normalizedY: Float): Point? {
        if (!isValidFrame(width, height)) return null
        if (!normalizedX.isFinite() || !normalizedY.isFinite()) return null
        if (normalizedX !in 0.03f..0.97f || normalizedY !in 0.12f..0.82f) return null
        val point = Point(width * normalizedX, height * normalizedY)
        if (point.y < height * 0.12f || point.y > height * 0.84f) return null
        return point
    }
}
