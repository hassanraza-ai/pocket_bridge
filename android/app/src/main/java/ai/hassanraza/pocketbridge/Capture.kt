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
import android.util.Range
import androidx.camera.core.resolutionselector.AspectRatioStrategy
import android.util.Size
import androidx.activity.ComponentActivity
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry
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
                     val geo: Boolean, val precise: Boolean, val battery: Boolean, val hd: Boolean, val speaker: Boolean = false,
                     val controller: String? = null, val light: Boolean = false, val proximity: Boolean = false,
                     val keyboard: Boolean = false, val radios: Boolean = false, val document: Boolean = false,
                     val display: Boolean = false, val exchange: Boolean = false) {
    val hasReadings get() = video || mic || motion || geo || battery || light || proximity
}

class Capture(owner: ComponentActivity, view: PreviewView,
              private val link: Link, private var changed: (String, Boolean) -> Unit) : SensorEventListener, LifecycleOwner {
    private val activity = owner.applicationContext
    private var surface: PreviewView? = view
    private var cameraPreview: Preview? = null
    private val preview get() = requireNotNull(surface)
    override val lifecycle = LifecycleRegistry(this)

    fun detach() {
        changed = { _, _ -> }
        cameraPreview?.setSurfaceProvider(null)
        surface = null
    }

    fun attach(view: PreviewView) {
        surface = view
        cameraPreview?.setSurfaceProvider(view.surfaceProvider)
    }

    private val sensors = activity.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val readings = Readings(activity, link) { stopSensor(it, false) }
    private val registered = mutableMapOf<Sensor, String>()
    private val lastEnvironmental = mutableMapOf<String, Long>()
    private val accuracy = mutableMapOf<Int, Int>()
    private var lastOrientation = -1L
    private var lastAccel = 0L
    private var lastGyro = 0L

    private fun register(type: Int, name: String, period: Int) {
        val sensor = sensors.getDefaultSensor(type) ?: return
        if (sensors.registerListener(this, sensor, period)) registered[sensor] = name
    }

    fun stopSensor(kind: String, byUser: Boolean = true) {
        for (sensor in registered.filterValues { it == kind }.keys) {
            registered.remove(sensor)
            sensors.unregisterListener(this, sensor)
        }
        readings.stopSensor(kind)
        link.endSensor(kind)
        changed(kind, byUser)
    }
    private val workers = Executors.newFixedThreadPool(2)
    private var provider: ProcessCameraProvider? = null
    @Volatile private var stopped = false
    private var lensCamera: androidx.camera.core.Camera? = null
    internal var pages: PageFrames? = null
        private set
    private val clock = FrameClock()

    internal fun torch(on: Boolean, report: (Boolean) -> Unit) {
        val camera = lensCamera
        if (camera == null || !camera.cameraInfo.hasFlashUnit()) return report(false)
        val task = camera.cameraControl.enableTorch(on)
        task.addListener({
            if (!stopped) report(runCatching { task.get() }.isSuccess)
        }, ContextCompat.getMainExecutor(activity))
    }

    internal fun focus(lock: Boolean, report: (Boolean) -> Unit) {
        val camera = lensCamera ?: return report(false)
        val control = camera.cameraControl
        if (!lock) {
            val task = control.cancelFocusAndMetering()
            task.addListener({ if (!stopped) report(runCatching { task.get() }.isSuccess) },
                ContextCompat.getMainExecutor(activity))
            return
        }
        if (preview.width == 0 || preview.height == 0) return report(false)
        val point = preview.meteringPointFactory.createPoint(preview.width / 2f, preview.height / 2f)
        val action = androidx.camera.core.FocusMeteringAction.Builder(point,
            androidx.camera.core.FocusMeteringAction.FLAG_AF).disableAutoCancel().build()
        if (!camera.cameraInfo.isFocusMeteringSupported(action)) return report(false)
        val task = control.startFocusAndMetering(action)
        task.addListener({
            if (!stopped) {
                val focused = runCatching { task.get().isFocusSuccessful }.getOrDefault(false)
                if (!focused) control.cancelFocusAndMetering()
                report(focused)
            }
        }, ContextCompat.getMainExecutor(activity))
    }
    private var inputBitmap: Bitmap? = null
    private val jpeg = ByteArrayOutputStream(128 * 1024)
    private var lastMotion = 0L
    private var acceleration: FloatArray? = null
    private var rotation: FloatArray? = null

    fun start(selection: Selection) {
        try {
            lifecycle.currentState = Lifecycle.State.RESUMED
            if (selection.geo || selection.battery) readings.start(selection)
            if (selection.motion) {
                register(Sensor.TYPE_ACCELEROMETER, "motion", 20000)
                register(Sensor.TYPE_GYROSCOPE, "motion", 20000)
                if ("motion" !in registered.values) stopSensor("motion", false)
            }
            if (selection.light) {
                if (link.sensorProtocol) register(Sensor.TYPE_LIGHT, "light", 200000)
                if ("light" !in registered.values) stopSensor("light", false)
            }
            if (selection.proximity) {
                if (link.sensorProtocol) register(Sensor.TYPE_PROXIMITY, "proximity", 200000)
                if ("proximity" !in registered.values) stopSensor("proximity", false)
            }
            if (selection.document) pages = PageFrames(link::send, link::pageStatus)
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
                val display = Preview.Builder().setTargetFrameRate(Range(30, 30)).build()
                cameraPreview = display
                surface?.let { display.setSurfaceProvider(it.surfaceProvider) }
                val size = if (hd) Size(1280, 720) else Size(640, 480)
                val target = Bitmap.createBitmap(size.width, size.height, Bitmap.Config.ARGB_8888)
                val canvas = Canvas(target)
                val strategy = ResolutionStrategy(size,
                    ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)
                val ratio = if (hd) AspectRatioStrategy.RATIO_16_9_FALLBACK_AUTO_STRATEGY
                            else AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY
                val selector = ResolutionSelector.Builder().setAspectRatioStrategy(ratio)
                    .setResolutionStrategy(strategy).build()
                val analysis = ImageAnalysis.Builder().setResolutionSelector(selector)
                    .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build()
                analysis.setAnalyzer(workers) { image ->
                    try {
                        if (!stopped && clock.accept(image.imageInfo.timestamp)) {
                            if (link.congested()) reduceQuality()
                            else if (pages?.repeatIfHeld() != true) frame(image, target, canvas)
                        }
                    } catch (_: Exception) {
                        link.fail("Could not encode the camera frame")
                    } finally { image.close() }
                }
                val lens = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
                lensCamera = camera.bindToLifecycle(this, lens, display, analysis)
            } catch (_: Exception) {
                link.fail("Camera unavailable. Check lens and permissions.")
            }
        }, ContextCompat.getMainExecutor(activity))
    }

    private var quality = 74
    private var stableFrames = 0
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)

    private fun reduceQuality() {
        quality = maxOf(38, quality - 4)
        stableFrames = 0
    }

    private fun frame(image: ImageProxy, target: Bitmap, canvas: Canvas) {
        val plane = image.planes[0]
        val pixels = plane.buffer.duplicate().apply { rewind() }
        val packed = plane.pixelStride == 4 && plane.rowStride == image.width * 4 &&
            pixels.remaining() >= image.width * image.height * 4
        val input = if (packed) {
            val previous = inputBitmap
            val bitmap = if (previous != null && previous.width == image.width && previous.height == image.height)
                previous
            else Bitmap.createBitmap(image.width, image.height, Bitmap.Config.ARGB_8888).also { inputBitmap = it }
            bitmap.copyPixelsFromBuffer(pixels)
            bitmap
        } else image.toBitmap()
        try {
            val page = pages
            val degrees = (image.imageInfo.rotationDegrees + (page?.angle ?: 0)) % 360
            val crop = page?.crop ?: 1f
            val direct = degrees == 0 && crop == 1f && input.width == target.width && input.height == target.height
            if (!direct) {
                val swap = degrees % 180 != 0
                val w = if (swap) input.height else input.width
                val h = if (swap) input.width else input.height
                val scale = min(target.width.toFloat() / w, target.height.toFloat() / h) * crop
                canvas.save()
                canvas.drawColor(Color.BLACK)
                canvas.translate(target.width / 2f, target.height / 2f)
                canvas.rotate(degrees.toFloat())
                canvas.scale(scale, scale)
                canvas.drawBitmap(input, -input.width / 2f, -input.height / 2f, paint)
                canvas.restore()
            }
            jpeg.reset()
            jpeg.write(1)
            val output = if (direct) input else target
            if (!output.compress(Bitmap.CompressFormat.JPEG, quality, jpeg) || stopped) return
            if (jpeg.size() > 512 * 1024 || link.congested()) {
                reduceQuality()
                return
            }
            if (page == null) link.send(jpeg.toByteArray()) else page.submit(jpeg.toByteArray())
            if (jpeg.size() > 192 * 1024) reduceQuality()
            else if (++stableFrames >= 90) {
                quality = min(74, quality + 1)
                stableFrames = 0
            }
        } finally { if (!packed) input.recycle() }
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
        val kind = registered[event.sensor] ?: return
        if (event.values.any { !it.isFinite() }) return
        if (kind != "motion") {
            val previous = lastEnvironmental[kind]
            if (previous != null && event.timestamp - previous < 100_000_000) return
            val value = event.values.firstOrNull()?.toDouble() ?: return
            if (value !in 0.0..(if (kind == "light") 1e7 else 1e5)) return
            lastEnvironmental[kind] = event.timestamp
            link.send(Telemetry.sensor(kind, value, event.timestamp / 1_000_000))
            return
        }
        if (event.values.size < 3) return
        accuracy[event.sensor.type] = event.accuracy.coerceIn(-1, 3)
        if (event.sensor.type == Sensor.TYPE_ACCELEROMETER) {
            acceleration = event.values.copyOf()
            lastAccel = event.timestamp
        } else {
            rotation = event.values.copyOf()
            lastGyro = event.timestamp
        }
        if (event.timestamp - lastAccel > 250_000_000) acceleration = null
        if (event.timestamp - lastGyro > 250_000_000) rotation = null
        if (link.sensorProtocol && (lastOrientation < 0 || event.timestamp - lastOrientation >= 500_000_000)) {
            lastOrientation = event.timestamp
            val display = surface?.display?.rotation ?: 0
            val metadata = JSONArray().put(display).put(accuracy[Sensor.TYPE_ACCELEROMETER] ?: org.json.JSONObject.NULL)
                .put(accuracy[Sensor.TYPE_GYROSCOPE] ?: org.json.JSONObject.NULL)
            link.send(Telemetry.sensor("orientation", metadata, event.timestamp / 1_000_000))
        }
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
        pages?.stop()
        lensCamera?.cameraControl?.enableTorch(false)
        lensCamera = null
        readings.stop()
        sensors.unregisterListener(this)
        registered.clear()
        provider?.unbindAll()
        cameraPreview = null
        surface = null
        lifecycle.currentState = Lifecycle.State.DESTROYED
        workers.shutdownNow()
    }
}
