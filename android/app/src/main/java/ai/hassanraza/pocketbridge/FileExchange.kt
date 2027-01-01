package ai.hassanraza.pocketbridge

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.graphics.Color
import android.os.Handler
import android.os.Looper
import android.text.InputFilter
import android.widget.*
import java.io.*
import java.security.MessageDigest
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit

/** One selected item. The file picker is outside the live session. */
internal class FileExchange(
    private val activity: Activity,
    private val panel: LinearLayout,
    private val link: Link,
    private val chosen: ChosenFile?,
    private val status: (String) -> Unit,
    private val export: (String, RandomAccessFile) -> Unit
) {
    private val main = Handler(Looper.getMainLooper())
    private val worker = ThreadPoolExecutor(1, 1, 0, TimeUnit.SECONDS, ArrayBlockingQueue(4))
    private val digest = MessageDigest.getInstance("SHA-256")
    @Volatile private var closed = false
    private var phase = "opening"
    private var item: SharedItem? = null
    private var input: InputStream? = null
    private var file: RandomAccessFile? = null
    private var text: ByteArrayOutputStream? = null
    private var offset = 0L

    private fun post(action: () -> Unit) {
        main.post { if (!closed) action() }
    }

    private fun submit(action: () -> Unit) {
        if (closed) return
        try {
            worker.execute {
                if (closed) return@execute
                try { action() }
                catch (_: Exception) { if (!closed) link.fail("Transfer stopped. Check the item, size or permissions.") }
                finally { if (closed) release() }
            }
        } catch (_: RuntimeException) {
            if (!closed) link.fail("Transfer queue full. Reconnect to try again.")
        }
    }

    private fun button(title: String, action: () -> Unit) {
        panel.addView(Button(activity).apply {
            this.text = title
            setOnClickListener { action() }
        })
    }

    private fun label(value: String) {
        panel.addView(TextView(activity).apply {
            this.text = value
            setTextColor(Color.WHITE)
            textSize = 16f
            isSaveEnabled = false
        })
    }

    private fun idle() {
        phase = "idle"
        post {
            status("Select one item to send or wait for your PC")
            panel.removeAllViews()
            if (chosen != null) {
                label("${chosen.item.name} · ${chosen.item.size} bytes")
                button("Offer file to PC") {
                    submit { offer(chosen.item, null) }
                }
            }
            val draft = EditText(activity).apply {
                hint = "Paste or type text for this PC"
                isSaveEnabled = false
                filters = arrayOf(InputFilter.LengthFilter(4096))
            }
            panel.addView(draft)
            button("Offer text to PC") {
                val data = draft.text.toString().toByteArray()
                if (data.size in 1..4096 && data.none { it == 0.toByte() })
                    submit { offer(SharedItem("text", "Text", data.size.toLong()), data) }
                else status("Select 1 to 4096 bytes of UTF-8 text")
            }
        }
    }

    private fun offer(value: SharedItem, data: ByteArray?) {
        if (phase != "idle") return
        item = value
        input = data?.inputStream()
        phase = "offered"
        post {
            panel.removeAllViews()
            status("Waiting for PC approval · ${value.size} bytes")
        }
        link.parcel(value.offer())
    }

    private fun review(value: SharedItem) {
        item = value
        phase = "review"
        post {
            panel.removeAllViews()
            status("Accept from your PC?")
            label("${value.name} · ${value.size} bytes")
            label("Verify the transfer before saving or copying. Leaving discards it.")
            button("Accept for review") { submit {
                if (phase != "review") return@submit
                if (value.kind == "text") text = ByteArrayOutputStream()
                else {
                    val tmp = File.createTempFile("incoming-", ".tmp", activity.cacheDir)
                    try {
                        file = RandomAccessFile(tmp, "rw")
                        check(tmp.delete()) // Only the open descriptor holds the temporary copy.
                    } finally { if (tmp.exists()) tmp.delete() }
                }
                phase = "receiving"
                post {
                    panel.removeAllViews()
                    status("Receiving from PC…")
                }
                link.parcel("next")
            } }
            button("Decline transfer") { submit {
                if (phase != "review") return@submit
                link.parcel("declined")
                complete("Transfer declined")
            } }
        }
    }

    private fun complete(message: String) {
        phase = "done"
        release()
        post {
            panel.removeAllViews()
            status(message)
        }
    }

    private fun progress() {
        if (offset % 262144L == 0L || offset == item!!.size) {
            val count = offset
            post { status("Transferring · $count of ${item!!.size} bytes") }
        }
    }

    private fun sendNext() {
        val source = input ?: requireNotNull(activity.contentResolver.openInputStream(requireNotNull(chosen).uri))
            .also { input = it }
        val length = minOf(65536L, item!!.size - offset).toInt()
        if (length == 0) {
            check(source.read() == -1)
            source.close()
            input = null
            phase = "verifying"
            link.parcel("digest:" + digest.result())
            return
        }
        val block = ByteArray(length + 1)
        block[0] = 13
        DataInputStream(source).readFully(block, 1, length)
        digest.update(block, 1, length)
        phase = "sending"
        offset += length
        link.parcelBytes(block)
        progress()
    }

    fun block(data: ByteArray) = submit {
        check(phase == "receiving")
        val length = minOf(65536L, item!!.size - offset).toInt()
        check(length > 0 && data.size == length + 1 && data[0] == 13.toByte())
        file?.write(data, 1, length) ?: requireNotNull(text).write(data, 1, length)
        digest.update(data, 1, length)
        offset += length
        progress()
        link.parcel("next")
    }

    private fun received(message: String) {
        val value = requireNotNull(item)
        check(offset == value.size && message == "digest:" + digest.result())
        val snippet = text?.toByteArray()?.decodeToString(throwOnInvalidSequence = true)
        check(snippet?.contains('\u0000') != true)
        phase = "done"
        link.parcel("done")
        post {
            status("Transfer verified")
            panel.removeAllViews()
            if (snippet != null) {
                label(snippet)
                button("Copy received text") {
                    activity.getSystemService(ClipboardManager::class.java)
                        ?.setPrimaryClip(ClipData.newPlainText("PocketBridge", snippet))
                    status("Copied · Clipboard history may retain this text")
                }
            } else {
                label("${value.name} · ${value.size} bytes")
                button("Stop and save file…") {
                    val handle = file
                    if (handle != null) {
                        file = null
                        export(value.name, handle)
                    }
                }
            }
        }
    }

    fun command(message: String) = submit {
        when {
            phase == "opening" && message == "ready" -> idle()
            phase == "idle" && message.startsWith("offer:") -> review(SharedItem.parse(message.substring(6)))
            phase == "offered" && message == "declined" -> complete("PC declined the transfer")
            phase in listOf("offered", "sending") && message == "next" -> sendNext()
            phase == "verifying" && message == "done" -> complete("PC verified the transfer")
            phase == "receiving" && message.startsWith("digest:") -> received(message)
            else -> error("Unexpected transfer state")
        }
    }

    private fun release() {
        runCatching { input?.close() }
        runCatching { file?.close() }
        input = null
        file = null
        text = null
    }

    fun stop() {
        closed = true
        worker.shutdownNow()
        main.removeCallbacksAndMessages(null)
        release()
    }
}
