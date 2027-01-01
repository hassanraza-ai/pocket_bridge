package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class TypingTest {
    @Test fun textAndSingleKeysAreSeparate() {
        for (line in listOf("", "a".repeat(97), "one\ntwo", "x\t", "☃")) assertNull(Pad.text(line))
        assertArrayEquals(byteArrayOf(11, 0, 65, 33), Pad.text("A!"))
        assertArrayEquals(byteArrayOf(11, 1), Pad.key(1))
        assertArrayEquals(byteArrayOf(4, 5, 0, 0), Pad.release())
    }
}
