package ai.hassanraza.pocketbridge

/** Use capture timestamps, not the jittery interval between analyzer callbacks. */
internal class FrameClock {
    private var next = Long.MIN_VALUE
    fun accept(timestamp: Long): Boolean {
        val period = 1_000_000_000L / 30
        // Allow 5 ms of sensor jitter. Re-anchor after a stall or a clock reset.
        if (next == Long.MIN_VALUE || timestamp - next > period || next - timestamp > 4 * period)
            next = timestamp
        if (timestamp + 5_000_000L < next) return false
        next += period
        return true
    }
}
