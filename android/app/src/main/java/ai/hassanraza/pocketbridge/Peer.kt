package ai.hassanraza.pocketbridge

import okhttp3.OkHttpClient
import okhttp3.Request
import java.net.Proxy
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

class Peer private constructor(val address: String, val tether: Boolean, private val fingerprint: ByteArray) {
    val usb get() = address == "127.0.0.1"
    val origin = "https://$address:8443"

    companion object {
        private val format = Regex("""https://([0-9.]{7,15}):8443/#(pb1|usb1|pbt1)=([a-f0-9]{64})""")

        fun scan(input: String): Peer? {
            val (ip, kind, hex) = format.matchEntire(input)?.destructured ?: return null
            val parts = ip.split('.').map { it.toIntOrNull() ?: return null }
            if (parts.size != 4 || parts.any { it !in 0..255 } || ip != parts.joinToString(".")) return null
            val (a, b) = parts
            if (kind == "usb1") {
                if (ip != "127.0.0.1") return null
            } else if (!(a == 10 || (a == 172 && b in 16..31) || (a == 192 && b == 168))) return null
            return Peer(ip, kind == "pbt1", ByteArray(32) { hex.substring(it * 2, it * 2 + 2).toInt(16).toByte() })
        }
    }

    internal fun sameReceiver(other: Peer) = MessageDigest.isEqual(fingerprint, other.fingerprint)

    internal fun matches(der: ByteArray): Boolean =
        MessageDigest.isEqual(fingerprint, MessageDigest.getInstance("SHA-256").digest(der))

    fun client(): OkHttpClient {
        val verifier = object : X509TrustManager {
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {
                throw CertificateException("Client certificates unsupported")
            }

            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                val leaf = chain.firstOrNull() ?: throw CertificateException("No certificate")
                leaf.checkValidity()
                if (!matches(leaf.encoded)) throw CertificateException("Scan the PC again")
            }
        }
        val tls = SSLContext.getInstance("TLS")
        tls.init(null, arrayOf(verifier), null)
        // Preserve OkHttp hostname checks. The QR authenticates this exact leaf.
        return OkHttpClient.Builder().sslSocketFactory(tls.socketFactory, verifier)
            .proxy(Proxy.NO_PROXY).followRedirects(false).followSslRedirects(false)
            .retryOnConnectionFailure(false).build()
    }

    fun request() = Request.Builder().url("$origin/ws").header("Origin", origin).build()
}
