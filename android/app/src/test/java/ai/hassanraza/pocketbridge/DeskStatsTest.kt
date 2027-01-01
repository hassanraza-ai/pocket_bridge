package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class DeskStatsTest {
    @Test fun noStaleSuccessOrInventedBattery() {
        assertTrue(DeskStats.power(9, false).contains("Low battery"))
        assertTrue(DeskStats.power(9, true).contains("Charging"))
        assertEquals("Battery unavailable", DeskStats.power(-1, false))
        assertTrue(DeskStats.readings(30, 50, 100).contains("30 fps"))
        assertTrue(DeskStats.readings(30, 50, 5500).contains("delayed"))
        assertEquals("Off", DeskStats.output(-4, true))
        assertEquals("No writes", DeskStats.output(0, false))
        assertEquals("Output failed", DeskStats.output(-2, false))
    }
}
