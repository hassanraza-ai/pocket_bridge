package ai.hassanraza.pocketbridge

import org.junit.Assert.assertArrayEquals
import org.junit.Test

class PadTest {
    @Test fun subpixelMotionSurvivesFramesButDoesNotCrossGestures() {
        val motion = PointerMotion()
        motion.add(.2f, -.2f)
        check(motion.take() == null)
        motion.add(.2f, -.2f)
        motion.add(.2f, -.2f)
        assertArrayEquals(Pad.move(1, -1), motion.take())
        motion.clear()
        motion.add(-.3f, .3f)
        check(motion.take() == null)
        motion.add(400f, -400f)
        assertArrayEquals(Pad.move(80, -80), motion.take())
        check(motion.take() == null)
    }

    @Test fun movementIsSignedAndBounded() {
        assertArrayEquals(byteArrayOf(4, 0, -80, 80), Pad.move(-800, 300))
        assertArrayEquals(byteArrayOf(4, 0, 4, -1), Pad.move(4, -1))
    }

    @Test fun clickAndScrollHaveNoOtherDeltas() {
        assertArrayEquals(byteArrayOf(4, 2, 0, 0), Pad.click(false))
        assertArrayEquals(byteArrayOf(4, 3, 0, 0), Pad.click(true))
        assertArrayEquals(byteArrayOf(4, 1, 0, 1), Pad.scroll(true))
        assertArrayEquals(byteArrayOf(4, 1, 0, -1), Pad.scroll(false))
    }
}
