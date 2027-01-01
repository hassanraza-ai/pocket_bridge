package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class PageFramesTest {
    @Test fun freezeDoesNotLeakANewerFrame() {
        val sent = mutableListOf<Int>()
        val held = mutableListOf<Boolean>()
        val page = PageFrames({ sent.add(it.first().toInt()) }, { held.add(it) })
        assertFalse(page.hold(true))
        page.submit(byteArrayOf(1))
        assertTrue(page.hold(true))
        page.submit(byteArrayOf(2))
        assertTrue(page.repeatIfHeld())
        assertEquals(0, page.rotate())
        assertEquals(listOf(1, 1, 1), sent)
        assertTrue(page.hold(false))
        assertFalse(page.repeatIfHeld())
        assertFalse(page.hold(true))
        page.submit(byteArrayOf(3))
        page.stop()
        page.submit(byteArrayOf(4))
        assertEquals(listOf(1, 1, 1, 3), sent)
        assertEquals(listOf(true, false), held)
    }

    @Test fun rotationAndCropAreBounded() {
        val page = PageFrames({}, {})
        assertEquals(listOf(90, 180, 270, 0), List(4) { page.rotate() })
        assertEquals(listOf(1.5f, 2f, 1f), List(3) { page.zoom() })
    }
}
