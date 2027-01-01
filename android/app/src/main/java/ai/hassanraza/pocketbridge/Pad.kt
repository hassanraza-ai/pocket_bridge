package ai.hassanraza.pocketbridge

/** Translate touch deltas to relative movement while limiting packet magnitude. */
object Pad {
    fun move(x: Int, y: Int) = byteArrayOf(4, 0,
        x.coerceIn(-80, 80).toByte(), y.coerceIn(-80, 80).toByte())

    fun scroll(up: Boolean) = byteArrayOf(4, 1, 0, if (up) 1 else -1)

    fun click(right: Boolean) = byteArrayOf(4, if (right) 3 else 2, 0, 0)
}
