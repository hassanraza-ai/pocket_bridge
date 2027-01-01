package ai.hassanraza.pocketbridge

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import okio.ByteString
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit

/** One foreground playback session. No microphone or screen capture is involved. */
internal class PhoneAudio(context: Context, private val muted: () -> Unit, private val failed: () -> Unit) {
    private val manager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private val attributes = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_UNKNOWN).build()
    private val handler = Handler(Looper.getMainLooper())
    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
        .setAudioAttributes(attributes).setOnAudioFocusChangeListener({ change ->
            if (change < 0 && !ended) {
                mute()
                muted()
            }
        }, handler).build()
    private data class Block(val data: ByteArray, val time: Long)
    private val blocks = ArrayBlockingQueue<Block>(4)
    @Volatile private var ended = false
    @Volatile private var enabled = false
    @Volatile private var level = .5f
    @Volatile private var track: AudioTrack? = null
    @Volatile var signalBlocks = 0
        private set
    val playing get() = enabled

    private val worker = Thread({ play() }, "PocketBridge audio").apply { start() }

    fun offer(packet: ByteString) {
        if (!enabled || ended) return
        val block = Block(packet.substring(1).toByteArray(), SystemClock.elapsedRealtime())
        if (!blocks.offer(block)) {
            blocks.poll()
            blocks.offer(block)
        }
    }

    fun enable(): Boolean {
        if (ended || manager.requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED)
            return false
        blocks.clear()
        enabled = true
        synchronized(this) { track?.setVolume(level) }
        return true
    }

    fun volume(percent: Int) {
        level = percent.coerceIn(0, 100) / 100f
        synchronized(this) { if (enabled) track?.setVolume(level) }
    }

    fun mute() {
        enabled = false
        synchronized(this) { track?.setVolume(0f) }
        blocks.clear()
        manager.abandonAudioFocusRequest(focus)
    }

    private fun play() {
        var output: AudioTrack? = null
        try {
            val channel = AudioFormat.CHANNEL_OUT_STEREO
            val format = AudioFormat.ENCODING_PCM_16BIT
            val minimum = AudioTrack.getMinBufferSize(48000, channel, format)
            check(minimum > 0)
            val player = AudioTrack.Builder().setAudioAttributes(attributes)
                .setAudioFormat(AudioFormat.Builder().setEncoding(format)
                    .setSampleRate(48000).setChannelMask(channel).build())
                .setTransferMode(AudioTrack.MODE_STREAM)
                .setBufferSizeInBytes(maxOf(minimum, 3840 * 3)).build()
            output = player
            check(player.state == AudioTrack.STATE_INITIALIZED)
            player.setVolume(0f)
            synchronized(this) {
                track = player
                if (enabled) player.setVolume(level)
            }
            player.play()
            while (!ended) {
                val block = blocks.poll(80, TimeUnit.MILLISECONDS) ?: continue
                if (!enabled || SystemClock.elapsedRealtime() - block.time > 100) continue
                val written = player.write(block.data, 0, block.data.size, AudioTrack.WRITE_BLOCKING)
                if (!ended) check(written == block.data.size)
                if (written > 0 && block.data.any { it.toInt() != 0 }) signalBlocks++
            }
        } catch (_: InterruptedException) {
            // Foreground session closed.
        } catch (_: Exception) {
            handler.post { if (!ended) failed() }
        } finally {
            synchronized(this) { track = null }
            output?.release()
        }
    }

    fun stop() {
        if (ended) return
        ended = true
        mute()
        worker.interrupt()
    }
}
