package ai.hassanraza.pocketbridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class InvitationTest {
    @Test fun acceptsOnlyPinnedInvitations() {
        val ticket = "e".repeat(32)
        val url = "https://192.168.42.15:8443/#pbt1=" + "c".repeat(64)
        val scan = "PBSCAN1\n$ticket\n$url"
        assertEquals(ticket, Peer.scan(scan)?.invitation)
        assertNull(Peer.scan(url)?.invitation)
        for (bad in listOf(scan + "\n", scan.replace(ticket, "bad"), scan.replace("PBSCAN1", "PBSCAN2"),
                scan.replace("192.168.42.15", "8.8.8.8"), scan.dropLast(1),
                scan.replace("192.168.42.15", "127.0.0.1").replace("pbt1", "usb1"))) {
            assertNull(Peer.scan(bad))
        }
    }
}
