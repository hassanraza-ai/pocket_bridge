package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class ApprovalWindowTest {
    @Test fun boundToOneAttemptAndOnePeer() {
        var now = 4L
        val gate = ApprovalWindow { now }
        val pc = Any()
        val first = gate.begin(pc)
        val fresh = gate.begin(pc)
        assertFalse(gate.finish(first, pc, true))
        assertTrue(gate.finish(fresh, pc, true))
        assertFalse(gate.finish(fresh, pc, true))
        val switched = gate.begin(pc)
        assertFalse(gate.finish(switched, Any(), true))
        assertFalse(gate.finish(switched, pc, true))
        val cancelled = gate.begin(pc)
        gate.cancel()
        assertFalse(gate.finish(cancelled, pc, true))
        val denied = gate.begin(pc)
        assertFalse(gate.finish(denied, pc, false))
        assertFalse(gate.finish(denied, pc, true))
        val expired = gate.begin(pc)
        now += 30_000
        assertFalse(gate.finish(expired, pc, true))
    }
}
