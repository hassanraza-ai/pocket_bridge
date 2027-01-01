package ai.hassanraza.pocketbridge

import android.os.Handler
import android.os.Looper
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString.Companion.toByteString
import java.util.concurrent.atomic.AtomicBoolean

/** One foreground session. UI callbacks are serialized on the main thread. */
class Link(
    private val peer: Peer, private var code: String,
    private val ready: () -> Unit, private val failed: (String) -> Unit,
    private val remembered: (String) -> Unit = {},
    private val pointerChanged: (Boolean) -> Unit
) : WebSocketListener() {
    private val handler = Handler(Looper.getMainLooper())
    private val ended = AtomicBoolean(false)
    private val client = peer.client()
    @Volatile private var socket: WebSocket? = null
    private var enrolling = peer.tether && code.startsWith("enroll:")
    private var paired = false
    private var requested = false
    private var granted = false

    fun beginSharing() = paired && !ended.get() && socket?.send("start") == true

    fun requestPointer() {
        if (paired && !requested && !ended.get()) {
            requested = true
            if (socket?.send("touch:request") != true) fail("Touchpad request failed")
        }
    }

    fun pointer(packet: ByteArray) {
        if (granted && !congested()) send(packet)
    }

    private val deadline = Runnable { fail("No response from the computer") }
    private val ping = object : Runnable {
        override fun run() {
            if (ended.get()) return
            if (socket?.send("ping") == true) handler.postDelayed(this, 5000)
            else fail("Disconnected")
        }
    }

    fun connect() {
        handler.postDelayed(deadline, 15000)
        socket = client.newWebSocket(peer.request(), this)
    }

    private fun arm() {
        handler.removeCallbacks(deadline)
        handler.postDelayed(deadline, 15000)
    }

    override fun onOpen(webSocket: WebSocket, response: Response) {
        handler.post {
            if (!ended.get()) webSocket.send(code)
            code = ""
        }
    }

    override fun onMessage(webSocket: WebSocket, text: String) {
        handler.post {
            if (ended.get()) return@post
            when {
                enrolling && !paired && text.matches(Regex("remembered:[a-f0-9]{64}")) -> {
                    enrolling = false
                    remembered(text.substringAfter(':'))
                }
                text == "ready" && !paired && !enrolling -> {
                    paired = true
                    arm()
                    handler.postDelayed(ping, 5000)
                    ready()
                }
                text == "pong" && paired -> arm()
                requested && (text == "touch:on" || text == "touch:off") -> {
                    granted = text == "touch:on"
                    if (!granted) requested = false
                    pointerChanged(granted)
                }
                else -> fail("Unexpected receiver response")
            }
        }
    }

    override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
        fail(if (code == 1008) "Check the current code on the computer" else "Computer stopped sharing")
    }

    override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
        fail(when {
            response?.code == 403 -> "Receiver address rejected. Scan its current QR again."
            response?.code == 503 -> "Receiver busy. Wait ten seconds and try again."
            t is javax.net.ssl.SSLException -> "Certificate check failed. Check both clocks and rescan the current QR."
            peer.usb -> "USB tunnel unavailable. Reconnect the data cable and restart the PC receiver in USB mode."
            t is java.net.ConnectException -> "PC refused the connection. Check the receiver address and port 8443."
            else -> "PC unreachable. Check tethering and the selected PC address, or try direct USB."
        })
    }

    fun fail(message: String) {
        handler.post { if (!ended.get()) failed(message) }
    }

    fun congested() = ended.get() || (socket?.queueSize() ?: Long.MAX_VALUE) > 32768

    fun send(packet: ByteArray) {
        val ws = socket ?: return
        if (!ended.get() && ws.queueSize() < 131072 && !ws.send(packet.toByteString()))
            fail("Unable to send data")
    }

    fun stop() {
        if (!ended.compareAndSet(false, true)) return
        handler.removeCallbacksAndMessages(null)
        code = ""
        socket?.cancel()
        client.connectionPool.evictAll()
        client.dispatcher.executorService.shutdown()
    }
}
