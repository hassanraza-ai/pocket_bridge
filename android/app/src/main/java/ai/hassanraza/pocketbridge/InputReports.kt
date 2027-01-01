package ai.hassanraza.pocketbridge

import java.nio.ByteBuffer
import kotlin.math.hypot
import kotlin.math.roundToInt

internal object InputReports {
    fun stick(x: Float, y: Float, deadZone: Float): Pair<Int, Int> {
        val length = hypot(x, y)
        val threshold = deadZone.coerceIn(0f, .4f)
        if (length <= threshold) return 0 to 0
        val scale = ((length - threshold) / (1f - threshold)).coerceAtMost(1f) * 127 / length
        return (x * scale).roundToInt() to (y * scale).roundToInt()
    }

    fun game(mask: Int, x: Int, y: Int) =
        byteArrayOf(7, mask.toByte(), x.coerceIn(-127, 127).toByte(), y.coerceIn(-127, 127).toByte())

    fun pen(down: Boolean, x: Float, y: Float, pressure: Float): ByteArray {
        fun quantize(value: Float, max: Int) = (value.coerceIn(0f, 1f) * max).roundToInt().toShort()
        return ByteBuffer.allocate(8).apply {
            put(9)
            put(if (down) 1.toByte() else 0.toByte())
            putShort(quantize(x, 32767))
            putShort(quantize(y, 32767))
            putShort(quantize(if (down) pressure else 0f, 1023))
        }.array()
    }
}
