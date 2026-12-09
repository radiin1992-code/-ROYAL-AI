package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.assertFalse
import org.junit.Test

class FrameValidatorTest {
    @Test fun acceptsFreshLandscapeFrame() {
        val result = FrameValidator.validate(FrameSnapshot(2400, 1080, 9_500), 10_000)
        assertTrue(result.accepted)
        assertEquals("accepted", result.reason)
    }

    @Test fun rejectsPortraitAndSmallFrames() {
        assertEquals("invalid_landscape_dimensions", FrameValidator.validate(FrameSnapshot(1080, 2400, 100), 200).reason)
        assertEquals("invalid_landscape_dimensions", FrameValidator.validate(FrameSnapshot(400, 200, 100), 200).reason)
    }

    @Test fun rejectsInvalidRotationAndClockValues() {
        assertEquals("invalid_rotation", FrameValidator.validate(FrameSnapshot(2400, 1080, 100, 45), 200).reason)
        assertEquals("invalid_monotonic_timestamp", FrameValidator.validate(FrameSnapshot(2400, 1080, -1), 200).reason)
        assertEquals("frame_from_future", FrameValidator.validate(FrameSnapshot(2400, 1080, 201), 200).reason)
        assertEquals("invalid_max_age", FrameValidator.validate(FrameSnapshot(2400, 1080, 100), 200, 0).reason)
    }

    @Test fun rejectsStaleFramesAtBoundary() {
        assertFalse(FrameValidator.validate(FrameSnapshot(2400, 1080, 9_249), 10_000).accepted)
        assertTrue(FrameValidator.validate(FrameSnapshot(2400, 1080, 9_250), 10_000).accepted)
    }
}
