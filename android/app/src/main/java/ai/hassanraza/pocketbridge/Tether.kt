package ai.hassanraza.pocketbridge

import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.SocketTimeoutException
import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread

/** Only a remembered PC can supply a new address and leaf pin. No replies over UDP. */
class Tether(private val key: String) {
    @Volatile private var running = true

    private fun tag(input: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key.toByteArray(), "HmacSHA256"))
        return mac.doFinal(input.toByteArray()).joinToString("") { "%02x".format(it) }
    }

    internal fun verify(message: String): Pair<Peer, String>? {
        val fields = message.split('|')
        if (fields.size != 4 || fields[0] != "pbt1" ||
            !fields[2].matches(Regex("[a-f0-9]{32}")) || fields[3].length != 64) return null
        val peer = Peer.scan(fields[1])?.takeIf { it.tether } ?: return null
        val expected = tag(message.substringBeforeLast('|'))
        if (!MessageDigest.isEqual(expected.toByteArray(), fields[3].toByteArray())) return null
        return peer to ("auto:" + tag("join|" + fields[1] + "|" + fields[2]))
    }

    fun listen(found: (Peer, String) -> Unit) {
        thread(isDaemon = true, name = "USB tether discovery") {
            while (running) {
                try {
                    DatagramSocket(38441).use { socket ->
                        socket.soTimeout = 800
                        val bytes = ByteArray(384)
                        while (running) {
                            val packet = DatagramPacket(bytes, bytes.size)
                            try { socket.receive(packet) } catch (_: SocketTimeoutException) { continue }
                            val match = verify(String(bytes, 0, packet.length, Charsets.US_ASCII)) ?: continue
                            if (running) found(match.first, match.second)
                        }
                    }
                } catch (_: IOException) {
                    Thread.sleep(1000)
                }
            }
        }
    }

    fun stop() { running = false }
}
