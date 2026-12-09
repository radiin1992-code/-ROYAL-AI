package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MatchTimerReaderTest {
    @Test fun parsesTimerOnlyFromTopCenter() {
        val result = MatchTimerReader.parse(
            listOf(TimerCandidate("2:34", 500, 60)),
            1000, 500
        )
        assertEquals(154, result.seconds)
        assertEquals("ocr_candidate_parsed", result.status)
    }

    @Test fun ignoresTimerLikeTextOutsideHud() {
        val result = MatchTimerReader.parse(
            listOf(TimerCandidate("1:23", 80, 60), TimerCandidate("0:45", 500, 300)),
            1000, 500
        )
        assertNull(result.seconds)
        assertEquals("timer_not_found", result.status)
    }

    @Test fun rejectsAmbiguousDifferentTimers() {
        val result = MatchTimerReader.parse(
            listOf(TimerCandidate("1:23", 500, 50), TimerCandidate("1:24", 510, 55)),
            1000, 500
        )
        assertNull(result.seconds)
        assertEquals("ambiguous_timer_candidates", result.status)
    }

    @Test fun rejectsPortraitGeometry() {
        val result = MatchTimerReader.parse(listOf(TimerCandidate("1:23", 300, 30)), 500, 1000)
        assertNull(result.seconds)
        assertEquals("unsupported_frame_geometry", result.status)
    }
}
