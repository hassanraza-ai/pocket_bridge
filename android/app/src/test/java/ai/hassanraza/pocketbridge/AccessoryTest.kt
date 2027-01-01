package ai.hassanraza.pocketbridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AccessoryTest {
    @Test fun boundedNamesAndBatteryLevels() {
        assertEquals("Earbuds", Accessory.label("Ear\nbuds", 1))
        assertEquals("Accessory 2", Accessory.label("AA:BB:CC:DD:EE:FF", 2))
        assertEquals("Accessory 3", Accessory.label(null, 3))
        assertEquals(32, Accessory.label("L".repeat(40), 4).length)
        assertEquals(100, Accessory.battery(byteArrayOf(100)))
        assertNull(Accessory.battery(byteArrayOf(-1)))
        assertNull(Accessory.battery(byteArrayOf(101)))
        assertNull(Accessory.battery(byteArrayOf(1, 2)))
        assertNull(Accessory.battery(null))
    }
}
