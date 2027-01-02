package ai.hassanraza.pocketbridge

import android.os.Handler
import android.os.Looper
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString.Companion.toByteString
import java.util.concurrent.atomic.AtomicBoolean

internal fun Peer.failureMessage(cause: Throwable): String = when {
    cause is javax.net.ssl.SSLException ->
        "Certificate check failed. Check both clocks and rescan the current QR."
    usb -> "USB tunnel unavailable. Reconnect the data cable and restart the PC receiver in USB mode."
    cause is java.net.ConnectException ->
        "PC refused the connection. Check the receiver is running on $address:8443."
    tether -> "PC unreachable. Check USB tethering and allow TCP 8443 on the PC’s tether interface."
    else -> "PC unreachable. Check the selected address and local network."
}

/** One foreground session. UI callbacks are serialized on the main thread. */
class Link(
    private val peer: Peer, private var code: String,
    private var ready: () -> Unit, private var failed: (String) -> Unit,
    private var remembered: (String) -> Unit = {},
    private var pointerChanged: (Boolean) -> Unit
) : WebSocketListener() {
    private val handler = Handler(Looper.getMainLooper())
    private val ended = AtomicBoolean(false)
    private val client = peer.client()
    @Volatile private var socket: WebSocket? = null
    private var enrolling = peer.tether && code.startsWith("enroll:")
    var compare: ((String) -> Unit)? = null
    private val scanning = code.removePrefix("enroll:").startsWith("scan:")
    private var compared = false
    private var paired = false
    private var parcelProtocol = false
    @Volatile private var exchange: FileExchange? = null

    internal fun startExchange(session: FileExchange): Boolean {
        if (!paired || !parcelProtocol || ended.get()) return false
        exchange = session
        return socket?.send("parcel:open") == true
    }

    internal fun parcel(message: String) {
        if (!idle && !ended.get() && socket?.send("parcel:$message") != true) fail("Transfer interrupted")
    }

    internal fun parcelBytes(block: ByteArray) {
        if (!idle && !ended.get() && socket?.send(block.toByteString()) != true) fail("Transfer interrupted")
    }

    private var displayProtocol = false
    @Volatile private var display: MonitorView? = null
    private val drawing = AtomicBoolean(false)
    private var nextFrame = 1

    internal fun requestDisplay(view: MonitorView): Boolean {
        if (!displayProtocol || !paired || ended.get() || display != null) return false
        display = view
        return socket?.send("screen:request") == true
    }

    @Volatile private var playback: PhoneAudio? = null
    private var awaitingSpeaker: (() -> PhoneAudio)? = null
    private var requested = false
    private var granted = false

    var canSwitch = false
        private set
    @Volatile private var idle = false
    private var onIdle: (() -> Unit)? = null
    private val idleTimeout = Runnable { fail("PC did not confirm stop. Disconnected.") }

    @Synchronized
    fun beginSharing(): Boolean {
        if (!paired || ended.get() || onIdle != null || socket?.send("start") != true) return false
        idle = false
        return true
    }

    @Synchronized
    fun pauseSharing(ready: () -> Unit) {
        if (!paired || ended.get() || idle || !canSwitch) return fail("Disconnected")
        idle = true
        onIdle = ready
        waiting = false
        handler.removeCallbacks(checkApproval)
        handler.removeCallbacks(inputTimeout)
        approved = false
        granted = false
        requested = false
        inputEnded = false
        inputProblem = null
        inputProgress = null
        mode = null
        lastButton = -200L
        drawing.set(false)
        nextFrame = 1
        clearTools()
        handler.postDelayed(idleTimeout, 10000)
        if (socket?.send("session:idle") != true) fail("Could not stop sharing. Disconnected.")
    }

    internal fun requestSpeaker(start: () -> PhoneAudio) {
        if (!paired || ended.get() || playback != null || awaitingSpeaker != null) return
        awaitingSpeaker = start
        if (socket?.send("speaker:request") != true) fail("Speaker request failed")
    }

    override fun onMessage(webSocket: WebSocket, bytes: okio.ByteString) {
        if (ended.get() || idle) return
        val sharing = exchange
        if (sharing != null) {
            if (bytes.size !in 2..65537 || bytes[0].toInt() != 13) return fail("Invalid transfer block")
            sharing.block(bytes.toByteArray())
            return
        }
        val monitor = display
        if (monitor != null) {
            if (!drawing.compareAndSet(false, true)) return fail("Too many display frames")
            val number = nextFrame++
            val picture = MonitorView.decode(bytes, number) ?: return fail("Invalid display frame")
            handler.post {
                if (!ended.get() && monitor === display) {
                    monitor.showFrame(picture) {
                        if (!ended.get() && monitor === display) {
                            drawing.set(false)
                            if (!webSocket.send("screen:ack:$number")) fail("Display connection lost")
                        }
                    }
                }
            }
            return
        }
        if (bytes.size != 3841 || bytes[0] != 8.toByte()) {
            fail("Unexpected playback format")
            return
        }
        playback?.offer(bytes)
    }

    private var mode: String? = null
    private var approved = false
    private var controllerReady: (() -> Unit)? = null

    private var approvalProtocol = false
    private var controllerProtocol = false
    private var waiting = false
    private var inputEnded = false
    private var expiresAt = 0L
    var inputProgress: ((String) -> Unit)? = null
    var inputProblem: ((String) -> Unit)? = null

    private val checkApproval = object : Runnable {
        override fun run() {
            if (!waiting || ended.get()) return
            if (android.os.SystemClock.elapsedRealtime() >= expiresAt) {
                fail("PC did not confirm input. Restart sharing with the updated desktop app.")
                return
            }
            if (approvalProtocol && socket?.send("input:check") != true) {
                fail("Lost the input connection")
                return
            }
            handler.postDelayed(this, 1500)
        }
    }

    private fun beginApproval() {
        waiting = true
        expiresAt = android.os.SystemClock.elapsedRealtime() + if (mode in listOf("tablet", "game")) 95000L else 50000L
        checkApproval.run()
    }

    private fun enableInput() {
        if (inputEnded || approved || granted) return
        waiting = false
        handler.removeCallbacks(checkApproval)
        if (requested) {
            granted = true
            pointerChanged(true)
        } else {
            approved = true
            controllerReady?.invoke()
            controllerReady = null
        }
    }

    private fun stopInput(message: String) {
        if (inputEnded) return
        inputEnded = true
        approved = false
        granted = false
        waiting = false
        controllerReady = null
        delivered = null
        handler.removeCallbacks(checkApproval)
        handler.removeCallbacks(inputTimeout)
        inputProblem?.invoke(message) ?: fail(message)
    }

    internal fun requestController(kind: String, ready: () -> Unit) {
        if (!paired || ended.get() || mode != null || kind !in listOf("game", "tablet", "keys", "remote", "slides", "media")) return
        mode = kind
        controllerReady = ready
        if (socket?.send("$kind:request") != true) fail("Control request failed")
        else if (controllerProtocol || kind != "game" && kind != "tablet") beginApproval()
    }

    internal fun report(packet: ByteArray) {
        val ws = socket ?: return
        if (!approved || ended.get()) return
        if (ws.queueSize() > 512) fail("Input connection stalled")
        else send(packet)
    }

    fun requestPointer() {
        if (paired && !requested && !ended.get()) {
            requested = true
            if (socket?.send("touch:request") != true) fail("Touchpad request failed")
            else beginApproval()
        }
    }

    var deskProtocol = false
        private set
    var health: ((Int, Int) -> Unit)? = null
    fun checkDesk() {
        if (deskProtocol && paired && !ended.get()) socket?.send("desk:check")
    }

    var buttonProtocol = false
        private set
    private var lastButton = -200L

    fun button(id: Int, done: () -> Unit): Boolean {
        val now = android.os.SystemClock.elapsedRealtime()
        if (!approved || ended.get() || delivered != null || now - lastButton < 200) return false
        if (!(mode == "slides" && id in 0..3 || mode == "media" && id in 16..19)) return false
        if (socket?.send(byteArrayOf(14, id.toByte()).toByteString()) != true) return false
        lastButton = now
        delivered = done
        handler.postDelayed(inputTimeout, 3000)
        return true
    }

    var inputProtocol = false
        private set
    private var delivered: (() -> Unit)? = null
    private val inputTimeout = Runnable { fail("Input response lost. Check the PC before retrying.") }

    fun pointer(packet: ByteArray) {
        if (!granted && !(approved && mode == "remote")) return
        if (packet[1].toInt() == 5) {
            if (socket?.send(packet.toByteString()) != true) fail("Unable to release the pointer")
        } else if (!congested()) send(packet)
    }

    fun key(packet: ByteArray, done: () -> Unit): Boolean {
        if (!approved || mode !in listOf("keys", "remote") || delivered != null || congested()) return false
        if (socket?.send(packet.toByteString()) != true) return false
        delivered = done
        handler.postDelayed(inputTimeout, 3000)
        return true
    }

    private val deadline = Runnable { fail("No response from ${peer.address}:8443. Check the PC receiver and firewall.") }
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

    var hotspotProtocol = false
        private set
    private var radioProtocol = false
    private var radioCommand: ((String) -> Unit)? = null

    fun startRadios(command: (String) -> Unit): Boolean {
        if (!radioProtocol || !paired || ended.get()) return false
        radioCommand = command
        return socket?.send("radios:start") == true
    }

    fun radio(data: String) {
        if (!ended.get() && radioCommand != null && socket?.send("radios:$data") != true)
            fail("Radio connection interrupted")
    }

    var documents = false
        private set

    fun pageStatus(frozen: Boolean) {
        if (!ended.get() && documents && socket?.send(if (frozen) "document:frozen" else "document:live") != true)
            fail("Lost the document camera connection")
    }

    private var callProtocol = false

    fun announceCall(video: Boolean, audio: Boolean) {
        if (!callProtocol || !paired || ended.get() || !(video || audio)) return
        val devices = if (video && audio) "video,audio" else if (video) "video" else "audio"
        if (socket?.send("call:$devices") != true) fail("Call connection lost. Reconnect to retry.")
    }

    var sensorProtocol = false
        private set

    fun endSensor(kind: String) {
        if (!sensorProtocol || ended.get()) return
        // Revocations must bypass the lossy sample queue.
        if (socket?.send(Telemetry.sensor(kind, null).toByteString()) != true)
            fail("Could not stop the sensor. Disconnecting.")
    }

    override fun onOpen(webSocket: WebSocket, response: Response) {
        handler.post {
            canSwitch = response.header("X-PocketBridge-Session") == "1"
            controllerProtocol = response.header("X-PocketBridge-Controllers") == "1"
            approvalProtocol = response.header("X-PocketBridge-Approval") == "1"
            deskProtocol = response.header("X-PocketBridge-Desk") == "1"
            buttonProtocol = response.header("X-PocketBridge-Buttons") == "1"
            inputProtocol = response.header("X-PocketBridge-Input") == "1"
            parcelProtocol = response.header("X-PocketBridge-Parcel") == "1"
            displayProtocol = response.header("X-PocketBridge-Screen") == "1"
            hotspotProtocol = response.header("X-PocketBridge-Hotspot") == "1"
            radioProtocol = response.header("X-PocketBridge-Radios") == "1"
            documents = response.header("X-PocketBridge-Document") == "1"
            callProtocol = response.header("X-PocketBridge-Call") == "1"
            sensorProtocol = response.header("X-PocketBridge-Sensors") == "1"
            if (!ended.get()) webSocket.send(code)
            code = ""
        }
    }

    override fun onMessage(webSocket: WebSocket, text: String) {
        handler.post {
            if (ended.get()) return@post
            when {
                scanning && !paired && !compared && text.matches(Regex("compare:[0-9]{6}")) -> {
                    compared = true
                    handler.removeCallbacks(deadline)
                    handler.postDelayed(deadline, 35000)
                    compare?.invoke(text.substringAfter(':'))
                }
                scanning && !compared -> fail("Scan the current pairing QR and try again.")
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
                text == "session:idle" && paired && onIdle != null -> {
                    handler.removeCallbacks(idleTimeout)
                    val done = onIdle
                    onIdle = null
                    done?.invoke()
                }
                idle -> Unit // Discard queued messages from the tool that is closing.
                paired && deskProtocol && text.matches(Regex("desk:-?[0-9]{1,3},-?[0-9]{1,3}")) -> {
                    val values = text.substringAfter(':').split(',')
                    health?.invoke(values[0].toInt(), values[1].toInt())
                }
                paired && exchange != null && text.startsWith("parcel:") && text.length <= 2055 ->
                    exchange?.command(text.substring(7))
                paired && display != null && text == "screen:unsupported" ->
                    fail("Extended display needs Sway 1.8+ and grim on Linux.")
                paired && display != null && text == "screen:expired" ->
                    fail("Display approval expired. Start a new session.")
                paired && display != null && text == "screen:off" ->
                    fail("Display stopped. Check the Sway layout or try Compact.")
                paired && radioCommand != null && text.matches(Regex("radios:(scan|read:[a-f0-9]{16})")) ->
                    radioCommand?.invoke(text.removePrefix("radios:"))
                delivered != null && (text == "keys:sent" && mode in listOf("remote", "keys") ||
                    text == "buttons:sent" && mode in listOf("slides", "media")) -> {
                    handler.removeCallbacks(inputTimeout)
                    val action = delivered
                    delivered = null
                    action?.invoke()
                }
                mode != null && text == "$mode:on" || requested && text == "touch:on" -> enableInput()
                mode != null && text == "$mode:off" || requested && text == "touch:off" ->
                    stopInput("Input declined or unavailable. Check your desktop settings.")
                approvalProtocol && paired && (requested || controllerProtocol && mode in listOf("game", "tablet") || mode in listOf("remote", "keys", "slides", "media")) &&
                    text.startsWith("input:") -> when (text) {
                    "input:active" -> enableInput()
                    "input:pending", "input:opening" -> if (waiting) inputProgress?.invoke(text.substringAfter(':'))
                    "input:declined" -> stopInput("Input declined on the PC")
                    "input:expired" -> stopInput("Input approval expired. Restart sharing to retry.")
                    "input:revoked" -> stopInput("Input stopped on the PC")
                    "input:unavailable" -> stopInput("Linux could not enable input. Check the desktop app for details.")
                    else -> fail("Unknown input status")
                }
                text == "speaker:on" && paired && awaitingSpeaker != null -> {
                    playback = awaitingSpeaker?.invoke()
                    awaitingSpeaker = null
                }
                text == "speaker:off" && paired -> fail("Phone speaker unavailable. Check the Linux desktop app.")
                else -> fail("Unexpected receiver response")
            }
        }
    }

    override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
        fail(when {
            mode in listOf("slides", "media") && delivered != null -> "Remote stopped. Check the focused app."
            delivered != null -> "Typing interrupted. Check the PC layout and Caps Lock before retrying."
            exchange != null && code !in listOf(1000, 1001) -> "Transfer stopped. Check the file or destination."
            code == 4002 -> "Disconnected after 30 minutes idle. Reconnect to resume."
            code == 4001 -> "Pairing cancelled or expired. Scan the new QR on your PC."
            code == 1008 && !paired -> "Check the current code on the computer"
            else -> "Computer stopped sharing"
        })
    }

    override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
        fail(when {
            response?.code == 403 -> "Receiver address rejected. Scan its current QR again."
            response?.code == 503 -> "Receiver busy. Wait ten seconds and try again."
            else -> peer.failureMessage(t)
        })
    }

    fun fail(message: String) {
        handler.post { if (!ended.get()) failed(message) }
    }

    fun congested() = ended.get() || (socket?.queueSize() ?: Long.MAX_VALUE) > 32768

    @Synchronized
    fun send(packet: ByteArray) {
        if (idle) return
        val ws = socket ?: return
        // A single large JPEG may still be draining when the next 20 ms
        // microphone block arrives. Preserve that audio, but bound the queue.
        val limit = if (packet.firstOrNull() == 2.toByte()) 544 * 1024L else 128 * 1024L
        if (!ended.get() && ws.queueSize() < limit && !ws.send(packet.toByteString()))
            fail("Unable to send data")
    }

    private fun clearTools() {
        awaitingSpeaker = null
        health = null
        exchange?.stop()
        exchange = null
        display = null
        radioCommand = null
        delivered = null
        controllerReady = null
        playback?.stop()
        playback = null
    }

    fun detach(onFailure: (String) -> Unit) {
        failed = onFailure
        ready = {}
        remembered = {}
        pointerChanged = {}
        compare = null
        health = null
        inputProgress = null
        inputProblem = null
    }

    fun attach(onFailure: (String) -> Unit, pointer: (Boolean) -> Unit) {
        failed = onFailure
        pointerChanged = pointer
    }

    fun stop() {
        if (!ended.compareAndSet(false, true)) return
        onIdle = null
        clearTools()
        handler.removeCallbacksAndMessages(null)
        code = ""
        socket?.cancel()
        client.connectionPool.evictAll()
        client.dispatcher.executorService.shutdown()
    }
}
