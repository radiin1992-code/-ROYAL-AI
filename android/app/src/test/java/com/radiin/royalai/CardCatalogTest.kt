package com.radiin.royalai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CardCatalogTest {
    @Test fun resolvesCanonicalNamesAndElixirCosts() {
        assertEquals(3, CardCatalog.find("Knight")?.elixirCost)
        assertEquals(7, CardCatalog.find("P.E.K.K.A")?.elixirCost)
        assertEquals(CardKind.SPELL, CardCatalog.find("Giant Snowball")?.kind)
        assertEquals(CardKind.BUILDING, CardCatalog.find("Inferno Tower")?.kind)
    }

    @Test fun includesTowerTroopsAndNoCostReferences() {
        assertEquals(CardKind.TOWER_TROOP, CardCatalog.find("Tower Princess")?.kind)
        assertNull(CardCatalog.find("Mirror")?.elixirCost)
        assertNotNull(CardCatalog.find("Spirit Empress"))
    }

    @Test fun catalogKeysAreUniqueAndCostsAreInRange() {
        val all = CardCatalog.all()
        assertTrue(all.size >= 100)
        assertEquals(all.size, all.map { CardCatalog.normalize(it.name) }.toSet().size)
        assertTrue(all.filter { it.elixirCost != null }.all { it.elixirCost in 1..10 })
    }
}
