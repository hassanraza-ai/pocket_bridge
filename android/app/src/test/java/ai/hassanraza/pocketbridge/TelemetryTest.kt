package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class TelemetryTest {
    @Test fun approximateModeReducesPrecision() {
        val fix = Telemetry.location(12.3425, -50.126, 5.0, false)
        assertEquals(5, fix.first().toInt())
        assertEquals("[12.34,-50.13,1000.0]", String(fix, 1, fix.size - 1))
    }

    @Test fun preciseModeAndBatteryUseProtocolUnits() {
        val fix = Telemetry.location(12.3425, -50.126, 5.0, true)
        assertEquals("[12.3425,-50.126,5.0]", String(fix, 1, fix.size - 1))
        assertArrayEquals(byteArrayOf(6, 75, 1), Telemetry.battery(75, true))
        assertArrayEquals(byteArrayOf(6, 0, 0), Telemetry.battery(0, false))
    }

    @Test fun malformedReadingsAreRejected() {
        assertThrows(IllegalArgumentException::class.java) { Telemetry.battery(101, false) }
        assertThrows(IllegalArgumentException::class.java) { Telemetry.location(Double.NaN, 0.0, 0.0, true) }
    }
}
