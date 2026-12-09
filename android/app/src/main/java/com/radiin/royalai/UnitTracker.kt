package com.radiin.royalai

import kotlin.math.hypot

data class UnitObservation(
    val name: String,
    val side: String,
    val x: Float,
    val y: Float,
    val confidence: Float
)

data class TrackedUnit(
    val trackId: Long,
    val observation: UnitObservation,
    val lastSeenAtMs: Long
)

/**
 * Associates frame detections with short-lived track IDs.
 * Greedy nearest-neighbour matching is intentionally conservative and scoped
 * by both unit name and team. It is not a multi-object Kalman tracker.
 */
class UnitTracker(
    private val maxDistance: Float = 0.075f,
    private val maxAgeMs: Long = 1400L
) {
    private var nextId = 1L
    private val tracks = mutableListOf<TrackedUnit>()

    @Synchronized
    fun update(observations: List<UnitObservation>, nowMs: Long): List<TrackedUnit> {
        tracks.removeAll { nowMs < it.lastSeenAtMs || nowMs - it.lastSeenAtMs > maxAgeMs }
        val unmatched = tracks.toMutableList()
        val result = observations.map { observation ->
            if (observation.name.isBlank() || observation.side !in setOf("blue", "red") ||
                !observation.x.isFinite() || !observation.y.isFinite() ||
                observation.x !in 0f..1f || observation.y !in 0f..1f ||
                !observation.confidence.isFinite() || observation.confidence !in 0f..1f) {
                return@map TrackedUnit(0L, observation, nowMs)
            }
            val candidate = unmatched
                .filter { it.observation.name == observation.name && it.observation.side == observation.side }
                .map { it to hypot(it.observation.x - observation.x, it.observation.y - observation.y) }
                .filter { it.second <= maxDistance }
                .minByOrNull { it.second }?.first
            if (candidate != null) unmatched.remove(candidate)
            val tracked = TrackedUnit(candidate?.trackId ?: nextId++, observation, nowMs)
            tracks.removeAll { it.trackId == tracked.trackId }
            tracks.add(tracked)
            tracked
        }
        return result
    }

    @Synchronized
    fun reset() {
        tracks.clear()
        nextId = 1L
    }
}
