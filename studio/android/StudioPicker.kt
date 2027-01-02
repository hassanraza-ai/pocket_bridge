package ai.hassanraza.pocketbridge

import android.app.Activity
import android.content.Intent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

/** Non-exported. Can return a selection, never a request to start capture. */
class StudioPicker : FlutterActivity() {
    override fun configureFlutterEngine(engine: FlutterEngine) {
        super.configureFlutterEngine(engine)
        MethodChannel(engine.dartExecutor.binaryMessenger, "pocketbridge/picker/v1")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "read" -> result.success(mapOf("mask" to intent.getIntExtra("mask", 0),
                        "available" to intent.getIntExtra("available", 0),
                        "paired" to intent.getBooleanExtra("paired", false)))
                    "apply" -> {
                        val bits = call.arguments as? Int
                        if (bits == null || bits !in 0..131071) {
                            result.error("selection", "Invalid device selection", null)
                        } else {
                            setResult(Activity.RESULT_OK, Intent().putExtra("mask", bits))
                            result.success(null)
                            finish()
                        }
                    }
                    "cancel" -> {
                        result.success(null)
                        finish()
                    }
                    else -> result.notImplemented()
                }
            }
    }
}
