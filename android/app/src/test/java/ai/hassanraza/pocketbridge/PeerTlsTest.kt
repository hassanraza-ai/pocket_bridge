package ai.hassanraza.pocketbridge

import okhttp3.Request
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import okio.ByteString.Companion.toByteString
import org.junit.Assert.*
import org.junit.Test
import javax.net.ssl.SSLException

class PeerTlsTest {
    private fun leaf(name: String = "localhost") =
        HeldCertificate.Builder().addSubjectAlternativeName(name).build()

    private fun checkConnection(serverLeaf: HeldCertificate, scanned: HeldCertificate, valid: Boolean) {
        val pin = scanned.certificate.encoded.toByteString().sha256().hex()
        val peer = requireNotNull(Peer.scan("https://192.168.1.4:8443/#pb1=$pin"))
        val tls = HandshakeCertificates.Builder().heldCertificate(serverLeaf).build()
        MockWebServer().use { server ->
            server.useHttps(tls.sslSocketFactory(), false)
            server.enqueue(MockResponse().setBody("paired"))
            server.start()
            // Exercise the same TLS client against a temporary loopback endpoint.
            val call = peer.client().newCall(Request.Builder().url(server.url("/")).build())
            if (valid) {
                call.execute().use { assertEquals("paired", it.body?.string()) }
            } else {
                assertThrows(SSLException::class.java) { call.execute().close() }
                assertEquals(0, server.requestCount)
            }
        }
    }

    @Test fun acceptsPinnedLeaf() {
        val cert = leaf()
        checkConnection(cert, cert, true)
    }

    @Test fun rejectsReplacement() = checkConnection(leaf(), leaf(), false)

    @Test fun rejectsWrongHostname() {
        val cert = leaf("other.invalid")
        checkConnection(cert, cert, false)
    }

    @Test fun rejectsExpiredCertificate() {
        val now = System.currentTimeMillis()
        val cert = HeldCertificate.Builder().addSubjectAlternativeName("localhost")
            .validityInterval(now - 86400000L, now - 3600000L).build()
        checkConnection(cert, cert, false)
    }
}
