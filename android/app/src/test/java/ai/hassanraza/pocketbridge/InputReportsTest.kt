package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class InputReportsTest {
    @Test fun centerAndRadialLimits() {
        assertEquals(0 to 0, InputReports.stick(.03f, .02f, .08f))
        assertEquals(127 to 0, InputReports.stick(3f, 0f, .2f))
        assertEquals(-90 to 90, InputReports.stick(-1f, 1f, .08f))
        assertArrayEquals(byteArrayOf(7, -1, -127, 127), InputReports.game(255, -255, 255))
    }

    @Test fun pressureBoundsAndRelease() {
        assertArrayEquals(byteArrayOf(9, 1, 0, 0, 127, -1, 2, 0), InputReports.pen(true, -2f, 5f, .5f))
        assertArrayEquals(byteArrayOf(9, 0, 64, 0, 0, 0, 0, 0), InputReports.pen(false, .5f, 0f, 1f))
    }
}
