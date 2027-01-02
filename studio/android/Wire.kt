package ai.hassanraza.pocketbridge

import android.os.SystemClock

internal class Wire(private val automatic: Boolean) {
    companion object {
        init { System.loadLibrary("pocket_core") }
    }
    private external fun step(state: Int, event: Int, elapsed: Int, limit: Int): Int
    @Volatile private var phase = 0
    private var entered = SystemClock.elapsedRealtime()
    val idle get() = phase >= 2

    @Synchronized private fun advance(event: Int): Boolean {
        val now = SystemClock.elapsedRealtime()
        val elapsed = (now - entered).coerceIn(0L, Int.MAX_VALUE.toLong()).toInt()
        phase = step(phase, event, elapsed, if (phase == 2) 10000 else 1800000)
        entered = now
        return phase != 4
    }
    fun ready() = advance(if (automatic) 2 else 1)
    fun pause() = advance(3)
    fun acknowledged() = advance(4)
    fun resume() = advance(5)
    fun close() { advance(6) }
}
