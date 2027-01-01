package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class FrameClockTest {
    @Test fun toleratesJitterAndDecimatesSixty() {
        for (rate in listOf(30, 60)) {
            val clock = FrameClock()
            val frames = (0 until rate * 60).count { i ->
                clock.accept(i * 1_000_000_000L / rate + (i % 3) * 1_000_000L)
            }
            assertEquals(1800, frames)
        }
    }

    @Test fun skipsBacklogAfterGapAndAcceptsSlowerSensors() {
        val clock = FrameClock()
        repeat(20) { assertTrue(clock.accept(it * 50_000_000L)) }
        assertTrue(clock.accept(5_000_000_000L))
        assertFalse(clock.accept(5_010_000_000L))
        assertTrue(clock.accept(0))
    }
}
