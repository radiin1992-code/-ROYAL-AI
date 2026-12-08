package com.radiin.royalai

/** Foreground check that tolerates ROYAL AI's own accessibility overlay window. */
internal object ForegroundGuard {
    const val MAX_EVENT_AGE_MS = 5000L

    fun isGameForeground(
        rootPackage: String?,
        lastEventPackage: String?,
        lastEventAgeMs: Long,
        gamePackage: String = "com.supercell.clashroyale",
        ownPackage: String? = null
    ): Boolean {
        // A non-app root is authoritative. Our own root can simply be the
        // TYPE_ACCESSIBILITY_OVERLAY covering the game, so fall back to the
        // most recent external app event instead of rejecting the game.
        if (rootPackage != null && rootPackage != ownPackage) {
            return rootPackage == gamePackage
        }
        val observedEvent = lastEventPackage?.takeIf {
            it != ownPackage && lastEventAgeMs in 0L..MAX_EVENT_AGE_MS
        }
        return observedEvent == gamePackage
    }
}