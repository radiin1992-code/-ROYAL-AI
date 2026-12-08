package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Test

class CardPlacementTouchPlannerTest {
    @Test fun mapsCardSlotAndArenaTargetToSameLandscapeFrame() {
        val command = ValidatedPlacementCommand("knight", 1, 0.5f, 0.6f, 20_000L)
        val plan = CardPlacementTouchPlanner.create(command, 1000, 500)
        assertNotNull(plan)
        assertEquals(498f, plan!!.selectX, 0.01f)
        assertEquals(455f, plan.selectY, 0.01f)
        assertEquals(500f, plan.placeX, 0.01f)
        assertEquals(300f, plan.placeY, 0.01f)
    }

    @Test fun rejectsPortraitAndInvalidSlotGeometry() {
        val command = ValidatedPlacementCommand("knight", 0, 0.5f, 0.6f, 20_000L)
        assertNull(CardPlacementTouchPlanner.create(command, 500, 1000))
    }

    @Test fun rejectsTargetOutsideArenaEvenIfCommandWasConstructedDirectly() {
        val command = ValidatedPlacementCommand("knight", 0, 0.5f, 0.95f, 20_000L)
        assertNull(CardPlacementTouchPlanner.create(command, 1000, 500))
    }
}
