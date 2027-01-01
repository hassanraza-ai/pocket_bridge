package ai.hassanraza.pocketbridge

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.SystemClock
import android.util.Size
import androidx.activity.ComponentActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import org.json.JSONArray
import java.io.ByteArrayOutputStream
import java.util.concurrent.Executors
import kotlin.math.min

data class Selection(val video: Boolean, val front: Boolean, val mic: Boolean, val motion: Boolean, val touch: Boolean,
                     val geo: Boolean, val precise: Boolean, val battery: Boolean, val hd: Boolean) {
    val hasReadings get() = video || mic || motion || geo || battery
}

class Capture(private val activity: ComponentActivity, private val preview: PreviewView,
              private val link: Link) : SensorEventListener {
    private val sensors = activity.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val readings = Readings(activity, link)
    private val workers = Executors.newFixedThreadPool(2)
    private var provider: ProcessCameraProvider? = null
    @Volatile private var stopped = false
    private var lastFrame = 0L
    private var lastMotion = 0L
    private var acceleration: FloatArray? = null
    private var rotation: FloatArray? = null

    fun start(selection: Selection) {
        try {
            if (selection.geo || selection.battery) readings.start(selection)
            if (selection.motion) {
                val available = listOf(Sensor.TYPE_ACCELEROMETER, Sensor.TYPE_GYROSCOPE)
                    .mapNotNull { sensors.getDefaultSensor(it) }
                    .map { sensors.registerListener(this, it, 20000) }
                if (available.none { it }) {
                    link.fail("Motion sensors unavailable")
                    return
                }
            }
            if (selection.video) startCamera(selection.front, selection.hd)
            if (selection.mic) workers.execute { record() }
        } catch (_: Exception) {
            link.fail("Cannot start the selected hardware")
        }
    }

    private fun startCamera(front: Boolean, hd: Boolean) {
        val future = ProcessCameraProvider.getInstance(activity)
        future.addListener({
            if (!stopped) try {
                val camera = future.get()
                provider = camera
                val display = Preview.Builder().build()
                display.setSurfaceProvider(preview.surfaceProvider)
                val size = if (hd) Size(1280, 720) else Size(640, 480)
                val target = Bitmap.createBitmap(size.width, size.height, Bitmap.Config.ARGB_8888)
                val strategy = ResolutionStrategy(size,
                    ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)
                val selector = ResolutionSelector.Builder().setResolutionStrategy(strategy).build()
                val analysis = ImageAnalysis.Builder().setResolutionSelector(selector)
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build()
                analysis.setAnalyzer(workers) { image ->
                    try {
                        val now = SystemClock.elapsedRealtime()
                        if (!stopped && !link.congested() && now - lastFrame >= (if (hd) 32L else 64L)) {
                            lastFrame = now
                            frame(image, target)
                        }
                    } catch (_: Exception) {
                        link.fail("Could not encode the camera frame")
                    } finally { image.close() }
                }
                val lens = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
                camera.bindToLifecycle(activity, lens, display, analysis)
            } catch (_: Exception) {
                link.fail("Camera unavailable. Check lens and permissions.")
            }
        }, ContextCompat.getMainExecutor(activity))
    }

    private var quality = 74
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)

    private fun frame(image: ImageProxy, target: Bitmap) {
        val input = image.toBitmap()
        try {
            val degrees = image.imageInfo.rotationDegrees
            val swap = degrees % 180 != 0
            val w = if (swap) input.height else input.width
            val h = if (swap) input.width else input.height
            val scale = min(target.width.toFloat() / w, target.height.toFloat() / h)
            Canvas(target).apply {
                drawColor(Color.BLACK)
                translate(target.width / 2f, target.height / 2f)
                rotate(degrees.toFloat())
                scale(scale, scale)
                drawBitmap(input, -input.width / 2f, -input.height / 2f, paint)
            }
            val output = ByteArrayOutputStream()
            output.write(1)
            if (target.compress(Bitmap.CompressFormat.JPEG, quality, output) && !stopped) {
                if (output.size() > 512 * 1024) quality = maxOf(32, quality - 10)
                else link.send(output.toByteArray())
            }
        } finally { input.recycle() }
    }

    private fun record() {
        var recorder: AudioRecord? = null
        try {
            if (activity.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                throw SecurityException()
            val channel = AudioFormat.CHANNEL_IN_MONO
            val format = AudioFormat.ENCODING_PCM_16BIT
            val size = AudioRecord.getMinBufferSize(48000, channel, format)
            require(size > 0)
            if (stopped) return
            val source = AudioRecord(MediaRecorder.AudioSource.MIC, 48000, channel, format, maxOf(size, 7680))
            recorder = source
            if (stopped) return
            source.startRecording()
            check(source.recordingState == AudioRecord.RECORDSTATE_RECORDING)
            val block = ByteArray(1921)
            block[0] = 2
            var offset = 1
            while (!stopped) {
                val count = source.read(block, offset, block.size - offset, AudioRecord.READ_BLOCKING)
                check(count > 0)
                offset += count
                if (offset == block.size) {
                    if (!stopped) link.send(block)
                    offset = 1
                }
            }
        } catch (_: Exception) {
            if (!stopped) link.fail("Microphone unavailable at 48 kHz")
        } finally {
            recorder?.release()
        }
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (stopped) return
        if (event.sensor.type == Sensor.TYPE_ACCELEROMETER) acceleration = event.values.copyOf()
        else rotation = event.values.copyOf()
        if (event.timestamp - lastMotion < 20_000_000) return
        lastMotion = event.timestamp
        val values = JSONArray().put(event.timestamp / 1_000_000.0)
        for (index in 0..2) values.put(acceleration?.get(index)?.toDouble())
        // Browser rotationRate alpha, beta, gamma correspond to z, x, y in degrees/s.
        for (index in listOf(2, 0, 1)) values.put(rotation?.get(index)?.let { Math.toDegrees(it.toDouble()) })
        link.send(byteArrayOf(3) + values.toString().toByteArray())
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    fun stop() {
        stopped = true
        readings.stop()
        sensors.unregisterListener(this)
        provider?.unbindAll()
        workers.shutdownNow()
    }
}
