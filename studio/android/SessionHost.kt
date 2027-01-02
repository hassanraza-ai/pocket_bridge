package ai.hassanraza.pocketbridge

import android.view.View
import android.view.ViewGroup
import android.widget.*
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import io.flutter.embedding.android.FlutterTextureView
import io.flutter.embedding.android.FlutterView
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.embedding.engine.dart.DartExecutor
import io.flutter.plugin.common.MethodChannel

/** Stay in MainActivity so CameraX, pairing and the foreground service retain their lifecycle. */
class SessionHost(
    private val activity: MainActivity, private val root: LinearLayout,
    private val status: TextView, private val summary: TextView,
    private val sensors: LinearLayout, private val playback: LinearLayout,
    private val volume: SeekBar, private val bluetooth: Switch, private val sound: Button,
    private val preview: View, private val link: () -> Link?, private val mode: () -> String,
    private val controls: Map<String, Button>, private val phase: () -> String
) : DefaultLifecycleObserver {
    private val engine = FlutterEngine(activity)
    private val surface = FlutterView(activity, FlutterTextureView(activity))
    private val channel = MethodChannel(engine.dartExecutor.binaryMessenger, "pocketbridge/session")
    private val header = List(3) { root.getChildAt(it) }
    private val scroll = root.getChildAt(3)
    private var visible = false
    private var resumed = false
    private var fallback = false
    private var revision = 0
    private var last: Map<String, Any>? = null
    private var generation = 0

    private var liveButtons = emptyMap<String, Button>()
    private var draft: EditText? = null
    private fun panelState(): Map<String, Any> {
        val commands = linkedMapOf<String, Button>()
        val lines = mutableListOf<String>()
        var editor: EditText? = null
        fun collect(view: View) {
            if (view.visibility != View.VISIBLE) return
            when (view) {
                is Button -> if (view.isEnabled) commands["tool" + commands.size] = view
                is EditText -> editor = view
                is TextView -> lines.add(view.text.toString().take(4096))
                is ViewGroup -> for (index in 0 until view.childCount) collect(view.getChildAt(index))
            }
        }
        val active = phase() == "live"
        if (active) {
            collect(sensors)
            if (playback.visibility == View.VISIBLE) {
                if (bluetooth.isEnabled) commands["route"] = bluetooth
                if (sound.isEnabled) commands["sound"] = sound
            }
        }
        if (commands != liveButtons || editor !== draft) revision++
        liveButtons = commands
        draft = editor
        return mapOf("mode" to mode(), "input" to (if (active) link()?.studioMode() else null).orEmpty(), "lines" to lines, "editor" to (editor != null),
            "volume" to if (active && playback.visibility == View.VISIBLE) volume.progress else -1)
    }

    private fun snapshot(): Map<String, Any> {
        val panel = panelState()
        val actions = (controls + liveButtons).filter { (id, button) -> (button.visibility == View.VISIBLE || id == "start") && button.isEnabled }
            .mapValues { (_, b) -> mapOf("label" to b.text.toString(), "on" to (b as? Switch)?.isChecked) }
        val next = mapOf("phase" to phase(), "status" to status.text.toString(),
            "summary" to summary.text.toString(), "actions" to actions, "panel" to panel)
        if (next != last) {
            // Changing the clock or the live sound level must not invalidate a tap.
            if (last?.get("phase") != next["phase"] || last?.get("actions") != actions ||
                last?.get("summary") != next["summary"] ||
                (last?.get("panel") as? Map<*, *>)?.get("mode") != panel["mode"] ||
                (last?.get("panel") as? Map<*, *>)?.get("input") != panel["input"]) revision++
            generation++
            last = next
        }
        return next + ("revision" to revision)
    }

    private fun layout() {
        val live = phase() == "live"
        val enabled = visible && !fallback
        surface.visibility = if (enabled) View.VISIBLE else View.GONE
        header.forEach { it.visibility = if (enabled) View.GONE else View.VISIBLE }
        val nativeSurface = live && preview.visibility == View.VISIBLE
        if (enabled && preview.parent !== root) {
            (preview.parent as? ViewGroup)?.removeView(preview)
            root.addView(preview, LinearLayout.LayoutParams(-1, 0, 1f))
        }
        scroll.visibility = if (enabled) View.GONE else View.VISIBLE
        sensors.alpha = if (enabled) 0f else 1f
        sensors.layoutParams = sensors.layoutParams.apply { height = if (enabled) 0 else -2 }
        sensors.importantForAccessibility = if (enabled) View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            else View.IMPORTANT_FOR_ACCESSIBILITY_AUTO
        val start = controls.getValue("start")
        if (enabled) start.visibility = View.GONE
        val height = if (nativeSurface) {
            val dp = if (mode() == "Document camera" || link()?.studioMode() != null) 510 else 280
            minOf((dp * activity.resources.displayMetrics.density).toInt(), activity.resources.displayMetrics.heightPixels * 2 / 3)
        } else -1
        if (surface.layoutParams.height != height) surface.layoutParams = LinearLayout.LayoutParams(-1, height)
    }

    private val refresh = object : Runnable {
        override fun run() {
            if (!resumed || fallback || !visible) return
            val before = generation
            val data = snapshot()
            if (generation != before) {
                layout()
                channel.invokeMethod("state", snapshot())
            }
            root.postDelayed(this, 200)
        }
    }

    private fun update() {
        root.removeCallbacks(refresh)
        layout()
        channel.invokeMethod("state", snapshot())
        root.postDelayed(refresh, 200)
    }

    fun requestCode(destination: EditText): Boolean {
        if (fallback || !visible || !resumed) return false
        val input = EditText(activity).apply {
            isSaveEnabled = false
            importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
            hint = "16-character code from your PC"
            inputType = android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        }
        val dialog = android.app.AlertDialog.Builder(activity)
            .setTitle("Enter the PC code")
            .setView(input)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Continue") { _, _ ->
                if (resumed && phase() == "pair") {
                    destination.setText(input.text.toString())
                    controls.getValue("start").performClick()
                }
            }.create()
        dialog.window?.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        dialog.show()
        input.requestFocus()
        return true
    }

    fun classic() {
        fallback = true
        layout()
        if (phase() in listOf("waiting", "pair", "standby")) controls.getValue("start").visibility = View.VISIBLE
    }

    fun mount() {
        surface.visibility = View.GONE
        root.addView(surface, 0, LinearLayout.LayoutParams(-1, -1))
        surface.attachToFlutterEngine(engine)
        activity.lifecycle.addObserver(this)
        channel.setMethodCallHandler { call, result ->
            when (call.method) {
                "read" -> result.success(snapshot())
                "ready" -> {
                    visible = true
                    update()
                    result.success(null)
                }
                "classic" -> {
                    classic()
                    result.success(null)
                }
                "control" -> {
                    val active = link()
                    if (!visible || !resumed || fallback || phase() != "live" || active == null ||
                        call.argument<Int>("revision") != revision || active.studioMode() != call.argument<String>("mode")) {
                        result.success(false)
                    } else {
                        fun n(key: String) = call.argument<Number>(key)?.toDouble()?.takeIf { it.isFinite() } ?: 0.0
                        val kind = active.studioMode()
                        val op = call.argument<String>("op")
                        val code = n("code").toInt()
                        when {
                            kind == "game" && op == "game" -> {
                                val axes = InputReports.stick(n("x").toFloat(), n("y").toFloat(), n("zone").toFloat())
                                active.report(InputReports.game(code and 255, axes.first, axes.second))
                            }
                            kind == "tablet" && op == "tablet" ->
                                active.report(InputReports.pen(code == 1, n("x").toFloat(), n("y").toFloat(), n("p").toFloat()))
                            kind == "touch" || kind == "remote" && op != "key" -> {
                                val packet = when (op) {
                                    "move" -> Pad.move(n("x").toInt(), n("y").toInt())
                                    "scroll" -> Pad.scroll(code > 0)
                                    "click" -> Pad.click(code == 1)
                                    "drag" -> Pad.drag()
                                    "release" -> Pad.release()
                                    "renew" -> Pad.renew()
                                    else -> null
                                }
                                if (packet != null) active.pointer(packet)
                                else return@setMethodCallHandler result.success(false)
                            }
                            kind in listOf("keys", "remote") && op == "key" -> {
                                val key = when (code) {
                                    0 -> Pad.text(call.argument<String>("text").orEmpty())
                                    in 1..13, in 32..37 -> Pad.key(code)
                                    else -> null
                                }
                                if (key == null || !active.key(key) { result.success(true) }) result.success(false)
                                return@setMethodCallHandler
                            }
                            else -> return@setMethodCallHandler result.success(false)
                        }
                        result.success(true)
                    }
                }
                "action" -> {
                    val id = call.argument<String>("id") ?: ""
                    snapshot()
                    val button = controls[id] ?: liveButtons[id]
                    if (id == "volume" && resumed && !fallback && phase() == "live" &&
                        playback.visibility == View.VISIBLE && call.argument<Int>("revision") == revision) {
                        volume.progress = (call.argument<Int>("value") ?: volume.progress).coerceIn(0, 100)
                    }
                    if (resumed && !fallback && call.argument<Int>("revision") == revision &&
                        button != null && button.isEnabled && (button.visibility == View.VISIBLE || id == "start") &&
                        (phase() == "live" || id != "stop") &&
                        (id != "start" || phase() in listOf("pair", "standby"))) {
                        if (liveButtons.containsKey(id)) {
                            val value = call.argument<String>("draft")
                            if (value != null && value.toByteArray().size <= 4096) draft?.setText(value)
                        }
                        button.performClick()
                    }
                    result.success(snapshot())
                    update()
                }
                else -> result.notImplemented()
            }
        }
        engine.navigationChannel.setInitialRoute("/session")
        engine.dartExecutor.executeDartEntrypoint(DartExecutor.DartEntrypoint.createDefault())
    }

    override fun onResume(owner: LifecycleOwner) {
        resumed = true
        engine.lifecycleChannel.appIsResumed()
        if (visible && !fallback) update()
    }
    override fun onPause(owner: LifecycleOwner) {
        resumed = false
        root.removeCallbacks(refresh)
        engine.lifecycleChannel.appIsInactive()
    }
    override fun onStop(owner: LifecycleOwner) { engine.lifecycleChannel.appIsPaused() }
    override fun onDestroy(owner: LifecycleOwner) {
        root.removeCallbacks(refresh)
        channel.setMethodCallHandler(null)
        surface.detachFromFlutterEngine()
        engine.destroy()
    }
}
