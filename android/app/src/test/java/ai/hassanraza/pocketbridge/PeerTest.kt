package ai.hassanraza.pocketbridge

import org.junit.Assert.*
import org.junit.Test

class PeerTest {
    private val pin = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    private val url = "https://192.168.42.10:8443/#pb1=$pin"

    @Test fun scansPrivateAddressesAndVerifiesExactLeaf() {
        val peer = requireNotNull(Peer.scan(url))
        assertTrue(peer.matches("abc".toByteArray()))
        assertFalse(peer.matches("abd".toByteArray()))
        assertEquals("https://192.168.42.10:8443/ws", peer.request().url.toString())
        assertEquals(peer.origin, peer.request().header("Origin"))
        for (ip in listOf("10.0.0.2", "172.16.0.1", "172.31.1.1"))
            assertNotNull(Peer.scan(url.replace("192.168.42.10", ip)))
    }

    @Test fun rejectsUnexpectedTargets() {
        for (ip in listOf("8.8.8.8", "localhost", "127.0.0.1", "172.32.0.1", "192.168.00.3",
                          "10.1.1.999", "192.168.0.1@other", "169.254.1.1", "10.0.1"))
            assertNull(Peer.scan(url.replace("192.168.42.10", ip)))
        assertNull(Peer.scan(url.replace("https", "http")))
        assertNull(Peer.scan(url.dropLast(1)))
        assertNull(Peer.scan(url + "/"))
        assertNull(Peer.scan(url.replace("8443", "443")))
    }

    @Test fun usbOnlyAcceptsExplicitLoopbackWithPin() {
        val usb = "https://127.0.0.1:8443/#usb1=$pin"
        val peer = requireNotNull(Peer.scan(usb))
        assertTrue(peer.usb)
        assertTrue(peer.matches("abc".toByteArray()))
        assertFalse(peer.matches("wrong".toByteArray()))
        assertFalse(requireNotNull(Peer.scan(url)).usb)
        for (bad in listOf("localhost", "127.0.0.2", "192.168.1.2", "0.0.0.0"))
            assertNull(Peer.scan(usb.replace("127.0.0.1", bad)))
        assertNull(Peer.scan(usb.replace("usb1", "pb1")))
        assertNull(Peer.scan(usb.dropLast(1)))
    }
}
