package ai.hassanraza.pocketbridge

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.view.Gravity
import android.view.MotionEvent
import kotlin.math.roundToInt
import android.view.WindowManager
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.view.PreviewView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.Lifecycle
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions

class MainActivity : ComponentActivity() {
    private var peer: Peer? = null
    private var capture: Capture? = null
    private var connection: Link? = null
    private lateinit var status: TextView
    private lateinit var settings: LinearLayout
    private lateinit var stopButton: Button
    private lateinit var code: EditText
    private lateinit var pad: LinearLayout
    private lateinit var touch: CheckBox
    private lateinit var geo: CheckBox
    private lateinit var precise: CheckBox
    private lateinit var battery: CheckBox
    private lateinit var padStatus: TextView
    private lateinit var preview: PreviewView
    private var pending: Selection? = null

    private val scanner = registerForActivityResult(ScanContract()) { result ->
        peer = result.contents?.let(Peer::scan)
        status.text = peer?.let { "Computer at " + it.address } ?: "Scan a PocketBridge desktop QR"
    }

    private val permission = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { grants ->
        val choice = pending
        pending = null
        if (choice != null && grants.isNotEmpty() && grants.all { (name, allowed) ->
                allowed || name == Manifest.permission.ACCESS_FINE_LOCATION
            } && (!choice.geo || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)
                    == PackageManager.PERMISSION_GRANTED)) connect(choice)
        else status.text = "Sharing requires permission for your selection"
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        val gap = (resources.displayMetrics.density * 20).toInt()
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(13, 20, 29))
            setPadding(gap, gap, gap, gap)
            ViewCompat.setOnApplyWindowInsetsListener(this) { view, insets ->
                val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
                view.setPadding(gap + bars.left, gap + bars.top, gap + bars.right, gap + bars.bottom)
                insets
            }
        }
        setContentView(ScrollView(this).apply { addView(content) })
        content.addView(TextView(this).apply {
            textSize = 28f
            text = "PocketBridge"
            setTextColor(Color.WHITE)
        })
        status = TextView(this).apply {
            textSize = 17f
            setTextColor(Color.rgb(114, 230, 195))
            text = "Scan the QR on your own computer"
            setPadding(0, gap, 0, gap)
        }
        content.addView(status)
        stopButton = Button(this).apply {
            text = "Stop sharing"
            visibility = View.GONE
            setOnClickListener { finishSession("Stopped") }
        }
        content.addView(stopButton)
        settings = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        content.addView(settings)
        settings.addView(Button(this).apply {
            text = "Scan computer QR"
            setOnClickListener {
                code.text.clear()
                peer = null
                scanner.launch(ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                    .setBeepEnabled(false).setPrompt("Scan your PocketBridge dashboard"))
            }
        })
        settings.addView(Button(this).apply {
            text = "Enter QR address manually"
            setOnClickListener {
                val address = EditText(this@MainActivity).apply {
                    hint = "Full address including fingerprint"
                    inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
                    isSaveEnabled = false
                    importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
                }
                android.app.AlertDialog.Builder(this@MainActivity)
                    .setTitle("Use only your own desktop address")
                    .setView(address)
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Use address") { _, _ ->
                        code.text.clear()
                        peer = Peer.scan(address.text.toString().trim())
                        status.text = peer?.let { "Computer at " + it.address } ?: "Invalid pairing address"
                    }.show()
            }
        })
        code = EditText(this).apply {
            hint = "One-use code from your computer"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            isSaveEnabled = false
            importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
            setSingleLine()
        }
        settings.addView(code)
        fun toggle(label: String) = CheckBox(this).apply {
            text = label
            textSize = 17f
            settings.addView(this)
        }
        val video = toggle("Camera")
        val front = toggle("Use front camera").apply { isEnabled = false }
        val hd = toggle("Experimental HD · 720p, up to 30 fps").apply { isEnabled = false }
        video.setOnCheckedChangeListener { _, active ->
            front.isEnabled = active
            hd.isEnabled = active
        }
        val audio = toggle("Microphone")
        val motion = toggle("Motion sensors")
        geo = toggle("Live location · approximate")
        precise = toggle("Request precise GPS").apply { isEnabled = false }
        geo.setOnCheckedChangeListener { _, selected ->
            precise.isEnabled = selected
            if (!selected) precise.isChecked = false
        }
        battery = toggle("Battery and charging")
        touch = toggle("Touchpad")
        settings.addView(Button(this).apply {
            text = "Start sharing"
            setOnClickListener {
                val selection = Selection(video.isChecked, front.isChecked, audio.isChecked, motion.isChecked, touch.isChecked,
                    geo.isChecked, precise.isChecked && geo.isChecked, battery.isChecked,
                    video.isChecked && hd.isChecked)
                if (peer == null) status.text = "Scan the computer QR first"
                else if (!selection.hasReadings && !selection.touch)
                    status.text = "Select at least one device"
                else if (!normalizedCode().matches(Regex("[a-f0-9]{16}")))
                    status.text = "Enter the 16-character code"
                else {
                    val needed = mutableListOf<String>()
                    if (selection.video) needed.add(Manifest.permission.CAMERA)
                    if (selection.mic) needed.add(Manifest.permission.RECORD_AUDIO)
                    needed.removeAll { checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
                    if (selection.geo) {
                        val coarse = Manifest.permission.ACCESS_COARSE_LOCATION
                        val fine = Manifest.permission.ACCESS_FINE_LOCATION
                        if (selection.precise && checkSelfPermission(fine) != PackageManager.PERMISSION_GRANTED)
                            needed.addAll(listOf(coarse, fine))
                        else if (checkSelfPermission(coarse) != PackageManager.PERMISSION_GRANTED)
                            needed.add(coarse)
                    }
                    if (needed.isEmpty()) connect(selection)
                    else {
                        pending = selection
                        permission.launch(needed.toTypedArray())
                    }
                }
            }
        })
        padStatus = TextView(this).apply { visibility = View.GONE }
        content.addView(padStatus)
        pad = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
        }
        val density = resources.displayMetrics.density
        var px = 0f
        var py = 0f
        val surface = TextView(this).apply {
            text = "Slide to move"
            gravity = Gravity.CENTER
            setBackgroundColor(Color.rgb(33, 55, 71))
            setOnTouchListener { view, event ->
                when (event.actionMasked) {
                    MotionEvent.ACTION_DOWN -> {
                        view.parent.requestDisallowInterceptTouchEvent(true)
                        px = event.x
                        py = event.y
                    }
                    MotionEvent.ACTION_MOVE -> {
                        if (event.pointerCount == 1) {
                            val dx = ((event.x - px) * 1.5f / density).roundToInt()
                            val dy = ((event.y - py) * 1.5f / density).roundToInt()
                            if (dx != 0 || dy != 0) connection?.pointer(Pad.move(dx, dy))
                        }
                        px = event.x
                        py = event.y
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL ->
                        view.parent.requestDisallowInterceptTouchEvent(false)
                }
                true
            }
        }
        pad.addView(surface, LinearLayout.LayoutParams(-1, gap * 10))
        fun row(first: String, second: String, action: (Boolean) -> ByteArray) {
            val buttons = LinearLayout(this)
            listOf(first, second).forEachIndexed { index, label ->
                buttons.addView(Button(this).apply {
                    text = label
                    setOnClickListener { connection?.pointer(action(index == 1)) }
                }, LinearLayout.LayoutParams(0, -2, 1f))
            }
            pad.addView(buttons)
        }
        row("Left click", "Right click", Pad::click)
        row("Scroll up", "Scroll down") { down -> Pad.scroll(!down) }
        content.addView(pad)
        preview = PreviewView(this).apply { visibility = View.GONE }
        content.addView(preview, LinearLayout.LayoutParams(-1, gap * 12))
        content.addView(TextView(this).apply {
            text = "Keep this screen open. Leaving it ends the session."
            setPadding(0, gap, 0, 0)
        })
    }

    private fun normalizedCode() = code.text.toString().filterNot { it.isWhitespace() }.lowercase()

    private fun connect(selection: Selection) {
        val target = peer ?: return
        if (connection != null || !lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) return
        settings.visibility = View.GONE
        stopButton.visibility = View.VISIBLE
        status.text = "Connecting to " + target.address
        try {
            val link = Link(target, normalizedCode(), {
                val active = connection ?: return@Link
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                status.text = "Sharing with " + target.address + "\n" + listOfNotNull(
                    (if (selection.hd) "Camera 720p" else "Camera").takeIf { selection.video }, "Microphone".takeIf { selection.mic },
                    (if (selection.precise && checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
                        == PackageManager.PERMISSION_GRANTED) "GPS" else "Approximate location").takeIf { selection.geo },
                    "Battery".takeIf { selection.battery },
                    "Motion".takeIf { selection.motion }, "Touchpad".takeIf { selection.touch }).joinToString(" · ")
                if (selection.video) preview.visibility = View.VISIBLE
                if (selection.hasReadings)
                    capture = Capture(this, preview, active).also { it.start(selection) }
                if (selection.touch) {
                    padStatus.visibility = View.VISIBLE
                    padStatus.text = "Allow touchpad access on the computer"
                    active.requestPointer()
                }
            }, ::finishSession) { granted ->
                pad.visibility = if (granted) View.VISIBLE else View.GONE
                padStatus.text = if (granted) "Pointer control enabled" else "Pointer control unavailable"
                if (!granted && !selection.hasReadings)
                    finishSession("Touchpad disabled, denied or revoked")
            }
            connection = link
            code.text.clear()
            link.connect()
        } catch (_: Exception) { finishSession("Unable to start the secure connection") }
    }

    private fun finishSession(reason: String) {
        connection?.stop()
        connection = null
        capture?.stop()
        capture = null
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        preview.visibility = View.GONE
        pad.visibility = View.GONE
        padStatus.visibility = View.GONE
        touch.isChecked = false
        geo.isChecked = false
        battery.isChecked = false
        stopButton.visibility = View.GONE
        settings.visibility = View.VISIBLE
        status.text = reason + (peer?.let { "\nComputer at " + it.address } ?: "")
    }

    override fun onStop() {
        pending = null
        code.text.clear()
        if (connection != null) finishSession("Sharing stopped")
        super.onStop()
    }
}
