package com.radiin.royalai

/** Fail-closed foreground check when Accessibility events are the only evidence. */
internal object ForegroundGuard {
    const val MAX_EVENT_AGE_MS = 1500L

    fun isGameForeground(
        rootPackage: String?,
        lastEventPackage: String?,
        lastEventAgeMs: Long,
        gamePackage: String = "com.supercell.clashroyale",
        ownPackage: String? = null
    ): Boolean {
        if (rootPackage == ownPackage && ownPackage != null) return false
        val observedRoot = rootPackage
        val observedEvent = lastEventPackage?.takeIf {
            it != ownPackage && lastEventAgeMs in 0L..MAX_EVENT_AGE_MS
        }
        val observedPackage = observedRoot ?: observedEvent
        return observedPackage == gamePackage
    }
}
