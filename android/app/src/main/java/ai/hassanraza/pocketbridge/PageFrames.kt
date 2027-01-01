package ai.hassanraza.pocketbridge

/** Keep only one encoded page. Reference updates and transmission share the same lock. */
internal class PageFrames(private val emit: (ByteArray) -> Unit, private val indicator: (Boolean) -> Unit) {
    private var last: ByteArray? = null
    private var stopped = false
    private var held = false
    @Volatile var angle = 0
        private set
    @Volatile var crop = 1f
        private set

    @Synchronized fun rotate(): Int {
        if (!held && !stopped) angle = (angle + 90) % 360
        return angle
    }
    @Synchronized fun zoom(): Float {
        if (!held && !stopped) crop = when (crop) { 1f -> 1.5f; 1.5f -> 2f; else -> 1f }
        return crop
    }

    @Synchronized fun hold(on: Boolean): Boolean {
        if (stopped || (on && last == null)) return false
        held = on
        if (!on) last = null
        indicator(on)
        return true
    }

    @Synchronized fun repeatIfHeld(): Boolean {
        if (stopped) return true
        if (!held) return false
        last?.let(emit)
        return true
    }

    @Synchronized fun submit(frame: ByteArray) {
        if (repeatIfHeld()) return
        last = frame
        emit(frame)
    }

    @Synchronized fun stop() {
        stopped = true
        last = null
        held = false
    }
}
