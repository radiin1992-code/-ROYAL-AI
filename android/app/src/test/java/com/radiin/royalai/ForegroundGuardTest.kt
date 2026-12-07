package com.radiin.royalai

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ForegroundGuardTest {
    @Test
    fun currentRootWindowIsAuthoritative() {
        assertTrue(
            ForegroundGuard.isGameForeground(
                rootPackage = "com.supercell.clashroyale",
                lastEventPackage = "com.android.settings",
                lastEventAgeMs = 9000L
            )
        )
        assertFalse(
            ForegroundGuard.isGameForeground(
                rootPackage = "com.android.settings",
                lastEventPackage = "com.supercell.clashroyale",
                lastEventAgeMs = 100L
            )
        )
    }

    @Test
    fun freshAccessibilityEventCanBeUsedWhenRootWindowIsUnavailable() {
        assertTrue(
            ForegroundGuard.isGameForeground(
                rootPackage = null,
                lastEventPackage = "com.supercell.clashroyale",
                lastEventAgeMs = ForegroundGuard.MAX_EVENT_AGE_MS
            )
        )
    }

    @Test
    fun staleOrFutureAccessibilityEventsFailClosed() {
        assertFalse(
            ForegroundGuard.isGameForeground(
                rootPackage = null,
                lastEventPackage = "com.supercell.clashroyale",
                lastEventAgeMs = ForegroundGuard.MAX_EVENT_AGE_MS + 1
            )
        )
        assertFalse(
            ForegroundGuard.isGameForeground(
                rootPackage = null,
                lastEventPackage = "com.supercell.clashroyale",
                lastEventAgeMs = -1L
            )
        )
    }
}
