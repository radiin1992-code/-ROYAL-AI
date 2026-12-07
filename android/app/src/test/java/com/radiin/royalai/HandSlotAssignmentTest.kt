package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HandSlotAssignmentTest {
    private val centers = listOf(0.311f, 0.498f, 0.687f, 0.875f)

    @Test
    fun oneDetectionCannotFillTwoOverlappingSlotWindows() {
        val result = HandSlotAssignment.assign(
            listOf(HandSlotAssignment.Candidate(0.405f, "hog_rider", 0.92f)),
            centers,
            0.105f
        )
        assertEquals(1, result.count { it != null })
        assertEquals("hog_rider", result.single { it != null }?.card)
    }

    @Test
    fun higherConfidenceDetectionWinsWithinSameSlot() {
        val result = HandSlotAssignment.assign(
            listOf(
                HandSlotAssignment.Candidate(0.30f, "knight", 0.61f),
                HandSlotAssignment.Candidate(0.32f, "archers", 0.94f)
            ),
            centers,
            0.105f
        )
        assertEquals("archers", result[0]?.card)
    }

    @Test
    fun detectionsAreAssignedToNearestAvailableSlot() {
        val result = HandSlotAssignment.assign(
            listOf(
                HandSlotAssignment.Candidate(0.405f, "hog_rider", 0.95f),
                HandSlotAssignment.Candidate(0.498f, "archers", 0.90f)
            ),
            centers,
            0.105f
        )
        assertEquals(2, result.count { it != null })
        assertEquals("hog_rider", result[0]?.card)
        assertEquals("archers", result[1]?.card)
    }

    @Test
    fun duplicateCardDetectionsCannotFillTwoHandSlots() {
        val result = HandSlotAssignment.assign(
            listOf(
                HandSlotAssignment.Candidate(0.311f, "hog_rider", 0.88f),
                HandSlotAssignment.Candidate(0.687f, "hog_rider", 0.96f)
            ),
            centers,
            0.105f
        )
        assertEquals(1, result.count { it != null })
        assertEquals("hog_rider", result.single { it != null }?.card)
    }

    @Test
    fun invalidCandidatesAreIgnored() {
        val result = HandSlotAssignment.assign(
            listOf(
                HandSlotAssignment.Candidate(Float.NaN, "knight", 0.9f),
                HandSlotAssignment.Candidate(0.31f, " ", 0.9f),
                HandSlotAssignment.Candidate(0.31f, "archers", 1.4f)
            ),
            centers,
            0.105f
        )
        assertNull(result[0])
    }
}
