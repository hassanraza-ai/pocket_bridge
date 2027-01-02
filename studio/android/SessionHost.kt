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

    private fun snapshot(): Map<String, Any> {
        val actions = controls.filter { (id, button) -> (button.visibility == View.VISIBLE || id == "start") && button.isEnabled }
            .mapValues { (_, b) -> mapOf("label" to b.text.toString(), "on" to (b as? Switch)?.isChecked) }
        val next = mapOf("phase" to phase(), "status" to status.text.toString(),
            "summary" to summary.text.toString(), "actions" to actions)
        if (next != last) {
            revision++
            last = next
        }
        return next + ("revision" to revision)
    }

    private fun layout() {
        val live = phase() == "live"
        val enabled = visible && !fallback
        surface.visibility = if (enabled) View.VISIBLE else View.GONE
        header.forEach { it.visibility = if (enabled) View.GONE else View.VISIBLE }
        scroll.visibility = if (!enabled || live) View.VISIBLE else View.GONE
        val start = controls.getValue("start")
        if (enabled) start.visibility = View.GONE
        val height = if (live) (146 * activity.resources.displayMetrics.density).toInt() else -1
        if (surface.layoutParams.height != height) surface.layoutParams = LinearLayout.LayoutParams(-1, height)
    }

    private val refresh = object : Runnable {
        override fun run() {
            if (!resumed || fallback || !visible) return
            val before = revision
            val data = snapshot()
            if (revision != before) {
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
                "action" -> {
                    val id = call.argument<String>("id") ?: ""
                    snapshot()
                    val button = controls[id]
                    if (resumed && !fallback && call.argument<Int>("revision") == revision &&
                        button != null && button.isEnabled && (button.visibility == View.VISIBLE || id == "start") &&
                        (phase() == "live" || id != "stop") &&
                        (id != "start" || phase() in listOf("pair", "standby"))) {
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
