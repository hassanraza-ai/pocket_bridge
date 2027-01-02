package ai.hassanraza.pocketbridge

import kotlin.math.roundToInt

/** Translate touch deltas to relative movement while limiting packet magnitude. */
object Pad {
    fun move(x: Int, y: Int) = byteArrayOf(4, 0,
        x.coerceIn(-80, 80).toByte(), y.coerceIn(-80, 80).toByte())

    fun scroll(up: Boolean) = byteArrayOf(4, 1, 0, if (up) 1 else -1)

    fun click(right: Boolean) = byteArrayOf(4, if (right) 3 else 2, 0, 0)
    fun drag() = byteArrayOf(4, 4, 0, 0)
    fun release() = byteArrayOf(4, 5, 0, 0)
    fun renew() = byteArrayOf(4, 6, 0, 0)

    fun text(line: String): ByteArray? {
        if (line.length !in 1..96 || line.any { it.code !in 32..126 }) return null
        return byteArrayOf(11, 0) + line.toByteArray(Charsets.US_ASCII)
    }

    fun key(op: Int): ByteArray {
        require(op in 1..13 || op in 32..37)
        return byteArrayOf(11, op.toByte())
    }
}

/** One relative packet per display frame. Keep fractional movement within this gesture. */
internal class PointerMotion {
    private var x = 0f
    private var y = 0f
    fun add(dx: Float, dy: Float) {
        x += dx
        y += dy
    }
    fun take(): ByteArray? {
        val dx = x.roundToInt()
        val dy = y.roundToInt()
        x -= dx
        y -= dy
        return if (dx == 0 && dy == 0) null else Pad.move(dx, dy)
    }
    fun clear() {
        x = 0f
        y = 0f
    }
}
