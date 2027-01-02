package ai.hassanraza.pocketbridge

import android.Manifest
import android.hardware.Sensor
import android.hardware.SensorManager
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.content.res.ColorStateList
import android.view.inputmethod.InputMethodManager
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
    private lateinit var backgroundChoice: Switch
    private var inService = false
    private var currentChoice: Selection? = null
    private val backgroundPrefs by lazy { getSharedPreferences("sharing", MODE_PRIVATE) }
    private val notifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        backgroundChoice.isChecked = granted && SharingService.available(this)
        if (!backgroundChoice.isChecked) status.text = "Enable notifications to manage sharing in the background."
    }
    private val minimize = object : androidx.activity.OnBackPressedCallback(false) {
        override fun handleOnBackPressed() {
            moveTaskToBack(true)
        }
    }

    private fun updateService(choice: Selection?) {
        if (!backgroundChoice.isChecked || !SharingService.start(this, choice) { finishSession("Disconnected") }) {
            if (inService) SharingService.end(this)
            inService = false
            minimize.isEnabled = false
            if (backgroundChoice.isChecked) {
                backgroundChoice.isChecked = false
                Toast.makeText(this, "Background mode unavailable. Keep PocketBridge open.", Toast.LENGTH_LONG).show()
            }
            return
        }
        inService = true
        minimize.isEnabled = true
    }

    private var probe: okhttp3.Call? = null
    private var peer: Peer? = null
    private var capture: Capture? = null
    private var connection: Link? = null
    private lateinit var status: TextView
    private lateinit var settings: LinearLayout
    private lateinit var stopButton: Button
    private lateinit var disconnectButton: Button
    private lateinit var scroller: ScrollView
    private lateinit var clearSelection: () -> Unit
    private lateinit var startButton: Button
    private lateinit var code: EditText
    private lateinit var pad: LinearLayout
    private lateinit var game: Switch
    private lateinit var slides: Switch
    private lateinit var mediaKeys: Switch
    private lateinit var tablet: Switch
    private lateinit var controller: ControllerPanel
    private lateinit var speaker: Switch
    private lateinit var screenMode: Switch
    private lateinit var fileMode: Switch
    private lateinit var chooseFile: Button
    private var chosenFile: ChosenFile? = null
    private var savingFile: java.io.RandomAccessFile? = null
    private var choosing = false

    private val selectDocument = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null || uri.scheme != "content") {
            choosing = false
            return@registerForActivityResult
        }
        Thread {
            val result = runCatching {
                val columns = arrayOf(android.provider.OpenableColumns.DISPLAY_NAME, android.provider.OpenableColumns.SIZE)
                requireNotNull(contentResolver.query(uri, columns, null, null, null)).use { cursor ->
                    check(cursor.moveToFirst())
                    val size = cursor.getColumnIndexOrThrow(columns[1])
                    check(!cursor.isNull(size))
                    ChosenFile(SharedItem("file", cursor.getString(cursor.getColumnIndexOrThrow(columns[0])),
                        cursor.getLong(size)), uri)
                }
            }.getOrNull()
            runOnUiThread {
                choosing = false
                if (!isDestroyed && !isFinishing && connection == null) {
                    fileMode.isChecked = true
                    chosenFile = result
                    chooseFile.text = result?.item?.name ?: "Choose file for PC"
                    status.text = if (result == null) "Choose a named file with a known size up to 32 MiB"
                        else "Selected · ${result.item.size} bytes. Start sharing to review."
                    listen()
                }
            }
        }.start()
    }

    private val saveDocument = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/octet-stream")
    ) { uri ->
        val handle = savingFile ?: return@registerForActivityResult
        savingFile = null
        if (uri == null || uri.scheme != "content") {
            handle.close()
            status.text = "Save cancelled. Temporary copy discarded."
            return@registerForActivityResult
        }
        Thread {
            val ok = runCatching {
                handle.use { file ->
                    file.seek(0)
                    requireNotNull(contentResolver.openOutputStream(uri, "w")).use { out ->
                        val data = ByteArray(65536)
                        while (true) {
                            val n = file.read(data)
                            if (n < 0) break
                            out.write(data, 0, n)
                        }
                    }
                }
            }.isSuccess
            runOnUiThread {
                if (!isDestroyed && connection == null)
                    status.text = if (ok) "File saved" else "Could not finish saving. Check the selected destination."
            }
        }.start()
    }

    override fun onDestroy() {
        val link = connection
        val camera = capture
        val target = peer
        val selection = currentChoice
        if (inService && link != null && camera != null && target != null && selection != null &&
            (selection.video || selection.mic) && !selection.document && !selection.touch && !selection.keyboard &&
            !selection.motion && !selection.geo && !selection.light && !selection.proximity && !selection.battery) {
            deskHandler.removeCallbacksAndMessages(null)
            SharingService.leaveCall(this, SharingService.Call(link, target, camera, selection))
            connection = null
            capture = null
        } else if (link != null) finishSession("Sharing stopped")
        savingFile?.close()
        savingFile = null
        super.onDestroy()
    }
    private var monitor: MonitorView? = null
    private lateinit var radioMode: Switch
    private var radios: PhoneRadios? = null
    private val nearby = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        radios?.permissionResult()
    }
    private lateinit var playbackPanel: LinearLayout
    private lateinit var bluetoothOutput: Switch
    private lateinit var sound: Button
    private lateinit var volume: SeekBar
    internal var phoneAudio: PhoneAudio? = null
        private set
    private lateinit var touch: Switch
    private lateinit var keyboard: Switch
    private lateinit var typingArea: LinearLayout
    private lateinit var trackpad: TextView
    private lateinit var pointerOptions: LinearLayout
    private var typing: TypingPanel? = null
    private var releasePointer: () -> Unit = {}
    private lateinit var geo: Switch
    private lateinit var precise: Switch
    private lateinit var motion: Switch
    private lateinit var light: Switch
    private lateinit var proximity: Switch
    private lateinit var sensorsPanel: LinearLayout
    private val deskHandler = android.os.Handler(android.os.Looper.getMainLooper())
    private lateinit var battery: Switch
    private lateinit var padStatus: TextView
    private lateinit var preview: PreviewView
    private lateinit var pairing: LinearLayout
    private lateinit var remember: Switch
    private lateinit var confirmSave: Switch
    private val confirmation by lazy { LocalConfirmation(this) }
    private lateinit var forget: Button
    private var listener: Tether? = null
    private var standby = false
    private var automatic = false
    private var sharing = false
    private var manual = false
    private var paused: Peer? = null
    private val trusted by lazy { TrustedPc(this) }
    private var pending: Selection? = null
    private var pickingTools = false
    private var applyTools: ((Int) -> Unit)? = null
    private val toolsResult = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        pickingTools = false
        if (!sharing && result.resultCode == RESULT_OK) {
            result.data?.getIntExtra("mask", -1)?.let { applyTools?.invoke(it) }
        }
    }

    private fun description(p: Peer): String =
        if (p.tether) "USB tether · " + p.address else if (p.usb) "Direct USB" else "Local network · " + p.address

    private fun showPeer(error: String) {
        remember.isChecked = false
        remember.visibility = if (peer?.tether == true) View.VISIBLE else View.GONE
        manual = peer != null
        status.setCompoundDrawablesWithIntrinsicBounds(if (peer?.usb == true || peer?.tether == true) R.drawable.ic_usb else 0, 0, 0, 0)
        cancelProbe()
        code.error = null
        code.visibility = if (peer?.invitation == null) View.VISIBLE else View.GONE
        val target = peer
        if (target == null) {
            status.text = error
            return
        }
        status.text = description(target) + "\nChecking PC connection…"
        // Check the scanned address and leaf pin before asking for a code.
        // No pairing request, code or device data is sent here.
        val client = target.client()
        val call = client.newCall(okhttp3.Request.Builder().url(target.origin + "/").head().build())
        call.timeout().timeout(6, java.util.concurrent.TimeUnit.SECONDS)
        probe = call
        call.enqueue(object : okhttp3.Callback {
            private fun report(message: String) {
                client.connectionPool.evictAll()
                client.dispatcher.executorService.shutdown()
                runOnUiThread {
                    if (probe === call && peer === target && connection == null) {
                        probe = null
                        status.text = description(target) + "\n" + message
                    }
                }
            }

            override fun onFailure(call: okhttp3.Call, e: java.io.IOException) {
                report(target.failureMessage(e))
            }

            override fun onResponse(call: okhttp3.Call, response: okhttp3.Response) {
                response.use {
                    report(if (it.isSuccessful && target.invitation != null)
                               "PC reachable. Choose devices, tap Start sharing and compare the numbers."
                           else if (it.isSuccessful) "PC reachable. Enter the separate code and select a device."
                           else "PC returned HTTP ${it.code}. Restart the receiver and scan again.")
                }
            }
        })
    }

    private fun cancelProbe() {
        probe?.cancel()
        probe = null
    }

    private fun promptCode() {
        status.text = "Enter the separate 16-character code from the PC."
        android.app.AlertDialog.Builder(this)
            .setTitle("Enter the pairing code")
            .setMessage("The QR selects the PC. Copy all four groups beside the QR into the code field, then choose what to share.")
            .setPositiveButton("Enter code") { _, _ ->
                code.requestFocus()
                code.post {
                    getSystemService(InputMethodManager::class.java)?.showSoftInput(code, InputMethodManager.SHOW_IMPLICIT)
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun promptDevice(video: Switch) {
        status.text = "Select a device, then tap Start sharing."
        android.app.AlertDialog.Builder(this)
            .setTitle("Choose what to share")
            .setItems(arrayOf("Battery only for a connection test", "Camera", "Pick devices myself")) { _, item ->
                if (item == 0) battery.isChecked = true
                if (item == 1) video.isChecked = true
                val target = if (item == 0) battery else video
                target.post { target.requestRectangleOnScreen(android.graphics.Rect(0, 0, target.width, target.height)) }
                status.text = if (item == 2) "Select a device, then tap Start sharing."
                    else target.text.toString() + " selected. Tap Start sharing."
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private val scanner = registerForActivityResult(ScanContract()) { result ->
        peer = result.contents?.let(Peer::scan)
        showPeer("Scan a PocketBridge desktop QR")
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
        onBackPressedDispatcher.addCallback(this, minimize)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        val density = resources.displayMetrics.density
        fun dp(px: Int) = (density * px).roundToInt()
        val gap = dp(16)
        val mint = Color.rgb(118, 234, 195)
        val muted = Color.rgb(172, 192, 213)
        val deep = Color.rgb(12, 21, 33)
        val tile = Color.rgb(22, 37, 55)
        fun card(color: Int, border: Int = color) = GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(14).toFloat()
            setStroke(dp(1), border)
        }
        fun View.row(height: Int = -2) {
            layoutParams = LinearLayout.LayoutParams(-1, height).apply { bottomMargin = dp(8) }
        }
        fun Button.style(primary: Boolean = false, icon: Int = 0) {
            row()
            minHeight = dp(52)
            setPadding(gap, dp(10), gap, dp(10))
            isAllCaps = false
            textSize = 16f
            setTextColor(if (primary) deep else Color.WHITE)
            background = android.graphics.drawable.RippleDrawable(
                ColorStateList.valueOf(0x3347d6b6), card(if (primary) mint else tile), null)
            if (icon != 0) setCompoundDrawablesWithIntrinsicBounds(icon, 0, 0, 0)
        }
        fun heading(label: String) = TextView(this).apply {
            text = label
            letterSpacing = .1f
            textSize = 12f
            setTextColor(muted)
            setPadding(0, dp(12), 0, dp(10))
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(deep)
            ViewCompat.setOnApplyWindowInsetsListener(this) { view, insets ->
                val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.ime())
                view.setPadding(gap + bars.left, dp(6) + bars.top, gap + bars.right, bars.bottom)
                insets
            }
        }
        setContentView(root)
        root.addView(TextView(this).apply {
            textSize = 23f
            text = "PocketBridge"
            setTypeface(typeface, android.graphics.Typeface.BOLD)
            setTextColor(Color.WHITE)
            val logo = getDrawable(R.drawable.brand)!!
            logo.setBounds(0, 0, dp(56), dp(56))
            setCompoundDrawables(logo, null, null, null)
            gravity = Gravity.CENTER_VERTICAL
        })
        status = TextView(this).apply {
            row()
            textSize = 15f
            setTextColor(mint)
            background = card(Color.rgb(17, 48, 51))
            text = "Enable USB tethering or select Trusted Wi-Fi on Linux. Scan the PC’s QR once."
            setPadding(dp(12), dp(10), dp(12), dp(10))
            compoundDrawablePadding = dp(10)
            gravity = Gravity.CENTER_VERTICAL
            setCompoundDrawablesWithIntrinsicBounds(R.drawable.ic_usb, 0, 0, 0)
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        root.addView(status)
        stopButton = Button(this).apply {
            style()
            background = card(Color.rgb(115, 45, 48))
            text = "Stop sharing"
            visibility = View.GONE
            setOnClickListener { stopSharing() }
        }
        disconnectButton = Button(this).apply {
            style()
            text = "Disconnect"
            visibility = View.GONE
            setOnClickListener { finishSession("Disconnected") }
        }
        root.addView(LinearLayout(this).apply {
            addView(stopButton, LinearLayout.LayoutParams(0, -2, 1f).apply { marginEnd = dp(6) })
            addView(disconnectButton, LinearLayout.LayoutParams(0, -2, 1f))
        })
        val content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        scroller = ScrollView(this).apply { addView(content) }
        root.addView(scroller, LinearLayout.LayoutParams(-1, 0, 1f))
        settings = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        content.addView(settings)
        pairing = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        settings.addView(pairing)
        pairing.addView(heading("01    PAIR WITH YOUR PC"))
        pairing.addView(Button(this).apply {
            style(icon = R.drawable.ic_scan)
            text = "Scan computer QR"
            setOnClickListener {
                cancelProbe()
                manual = true
                code.text.clear()
                peer = null
                scanner.launch(ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                    .setBeepEnabled(false).setPrompt("Scan your PocketBridge dashboard"))
            }
        })
        pairing.addView(Button(this).apply {
            style(icon = R.drawable.ic_keyboard)
            text = "Enter QR address manually"
            setOnClickListener {
                cancelProbe()
                manual = true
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
                    .setOnDismissListener { manual = peer != null }
                    .setPositiveButton("Use address") { _, _ ->
                        code.text.clear()
                        peer = Peer.scan(address.text.toString().trim())
                        showPeer("Invalid pairing address")
                    }.show()
            }
        })
        code = EditText(this).apply {
            row()
            hint = "16-character code from your PC"
            setHintTextColor(muted)
            setTextColor(Color.WHITE)
            background = card(deep, Color.rgb(69, 92, 119))
            setPadding(gap, dp(15), gap, dp(15))
            textSize = 16f
            contentDescription = "Pairing code"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            isSaveEnabled = false
            importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
            setSingleLine()
        }
        pairing.addView(code)
        remember = Switch(this).apply {
            row()
            minHeight = dp(52)
            text = "Reconnect to this PC automatically"
            setTextColor(mint)
            textSize = 16f
            visibility = View.GONE
        }
        pairing.addView(remember)
        confirmSave = Switch(this).apply {
            row()
            minHeight = dp(52)
            isSaveEnabled = false
            text = "Confirm this save with biometrics"
            setTextColor(mint)
            textSize = 16f
            visibility = View.GONE
        }
        pairing.addView(confirmSave)
        remember.setOnCheckedChangeListener { _, checked ->
            confirmSave.isChecked = false
            confirmSave.visibility = if (checked && android.os.Build.VERSION.SDK_INT >= 30)
                View.VISIBLE else View.GONE
        }
        forget = Button(this).apply {
            style()
            text = "Forget trusted PC"
            visibility = if (trusted.saved) View.VISIBLE else View.GONE
            setOnClickListener {
                listener?.stop()
                listener = null
                paused = null
                val cleared = trusted.forget()
                visibility = View.GONE
                peer = null
                manual = false
                finishSession(if (cleared) "PC forgotten" else "Check storage and forget the phone on your PC")
                remember.visibility = View.GONE
                remember.isChecked = false
            }
        }
        settings.addView(forget)
        settings.addView(heading("02    CHOOSE WHAT TO SHARE"))
        var rendering = false
        var renderChoices: () -> Unit = {}
        fun refreshChoices() {
            if (!rendering) renderChoices()
        }
        fun changeSelection(change: () -> Unit) {
            rendering = true
            try { change() } finally {
                rendering = false
                refreshChoices()
            }
        }
        val presets = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        settings.addView(presets)
        backgroundChoice = Switch(this).apply {
            row()
            isSaveEnabled = false
            text = "Keep sharing in background"
            setTextColor(Color.WHITE)
            setPadding(dp(12), dp(12), dp(12), dp(12))
            background = card(tile)
            isChecked = backgroundPrefs.getBoolean("keep", false) && SharingService.available(this@MainActivity)
            setOnCheckedChangeListener { _, checked ->
                if (checked && !SharingService.available(this@MainActivity)) {
                    isChecked = false
                    if (android.os.Build.VERSION.SDK_INT >= 33 &&
                        checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
                        notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
                    else status.text = "Allow notifications in Android settings first."
                }
                backgroundPrefs.edit().putBoolean("keep", isChecked).apply()
                if (standby && connection != null) updateService(null)
            }
        }
        settings.addView(backgroundChoice)
        settings.addView(TextView(this).apply {
            text = "Keep selected devices live after Home or Back. Use the notification to disconnect."
            setTextColor(muted)
            setPadding(dp(4), 0, dp(4), dp(8))
        })
        val summary = TextView(this).apply {
            textSize = 14f
            setTextColor(mint)
            setPadding(dp(6), dp(10), dp(6), dp(8))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        settings.addView(summary)
        settings.addView(heading("CUSTOMIZE YOUR SESSION"))
        fun toggle(label: String, icon: Int) = Switch(this).apply {
            row()
            text = label
            isSaveEnabled = false
            textSize = 16f
            minHeight = dp(52)
            setTextColor(Color.WHITE)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            background = card(tile)
            compoundDrawablePadding = dp(12)
            setCompoundDrawablesWithIntrinsicBounds(icon, 0, 0, 0)
            thumbTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()),
                intArrayOf(mint, muted))
            trackTintList = ColorStateList.valueOf(Color.rgb(66, 87, 111))
            settings.addView(this)
        }
        val video = toggle("Camera", R.drawable.ic_camera)
        val front = toggle("Use front camera", R.drawable.ic_flip).apply { visibility = View.GONE }
        val hd = toggle("HD · 720p at 30 fps", R.drawable.ic_hd).apply {
            isChecked = true
            visibility = View.GONE
        }
        val document = toggle("Document camera", R.drawable.ic_camera).apply {
            visibility = View.GONE
            setOnCheckedChangeListener { _, enabled ->
                if (enabled) front.isChecked = false
                front.isEnabled = !enabled
                refreshChoices()
            }
        }
        video.setOnCheckedChangeListener { _, active ->
            if (!active) document.isChecked = false
            document.visibility = if (active) View.VISIBLE else View.GONE
            front.visibility = if (active) View.VISIBLE else View.GONE
            hd.visibility = front.visibility
            refreshChoices()
        }
        val audio = toggle("Microphone", R.drawable.ic_mic)
        touch = toggle("Touchpad", R.drawable.ic_pointer)
        keyboard = toggle("Keyboard", R.drawable.ic_keyboard)
        settings.addView(heading("ADD SENSOR READINGS"))
        val manager = getSystemService(SensorManager::class.java)
        fun present(type: Int) = manager?.getDefaultSensor(type) != null
        motion = toggle("Motion sensors", R.drawable.ic_motion)
        motion.visibility = if (present(Sensor.TYPE_ACCELEROMETER) || present(Sensor.TYPE_GYROSCOPE)) View.VISIBLE else View.GONE
        light = toggle("Ambient light · lux", R.drawable.ic_motion)
        light.visibility = if (present(Sensor.TYPE_LIGHT)) View.VISIBLE else View.GONE
        proximity = toggle("Proximity · cm", R.drawable.ic_motion)
        proximity.visibility = if (present(Sensor.TYPE_PROXIMITY)) View.VISIBLE else View.GONE
        geo = toggle("Live location · approximate", R.drawable.ic_location)
        precise = toggle("Request precise GPS", R.drawable.ic_location).apply { visibility = View.GONE }
        geo.setOnCheckedChangeListener { _, selected ->
            precise.visibility = if (selected) View.VISIBLE else View.GONE
            if (!selected) precise.isChecked = false
            refreshChoices()
        }
        battery = toggle("Battery and charging", R.drawable.ic_battery)
        settings.addView(heading("STANDALONE TOOLS · PICK ONE"))
        speaker = toggle("Use phone as speaker", R.drawable.ic_speaker)
        game = toggle("Gamepad", R.drawable.ic_gamepad)
        tablet = toggle("Drawing tablet", R.drawable.ic_pen)
        radioMode = toggle("Phone radios · Bluetooth and hotspot", R.drawable.ic_radio)
        slides = toggle("Slide remote", R.drawable.ic_monitor)
        mediaKeys = toggle("Media remote", R.drawable.ic_speaker)
        screenMode = toggle("Extended display · Sway", R.drawable.ic_monitor)
        fileMode = toggle("Files and text", R.drawable.ic_transfer)
        chooseFile = Button(this).apply {
            style()
            text = "Choose file for PC"
            visibility = View.GONE
            isSaveEnabled = false
            setOnClickListener {
                if (!choosing) {
                    choosing = true
                    runCatching { selectDocument.launch(arrayOf("*/*")) }.onFailure {
                        choosing = false
                        status.text = "Android document picker unavailable"
                    }
                }
            }
        }
        settings.addView(chooseFile)
        val exclusive = listOf(speaker, game, tablet, radioMode, screenMode, fileMode, slides, mediaKeys)
        for (choice in exclusive) {
            choice.setOnCheckedChangeListener { _, selected ->
                if (choice == fileMode) {
                    chooseFile.visibility = if (selected) View.VISIBLE else View.GONE
                    if (!selected) {
                        chosenFile = null
                        chooseFile.text = "Choose file for PC"
                    }
                }
                for (item in listOf(video, audio, motion, geo, touch, keyboard, battery, light, proximity)) {
                    if (selected) item.isChecked = false
                    item.isEnabled = !selected
                }
                exclusive.forEach { it.isEnabled = !selected || it == choice }
                refreshChoices()
            }
        }
        val devices = listOf(video, audio, touch, keyboard, motion, geo, battery, light, proximity)
        val profiles = linkedMapOf<Button, Set<Switch>>()
        fun preset(label: String, icon: Int, vararg selected: Switch) {
            if (profiles.size % 2 == 0) presets.addView(LinearLayout(this))
            val option = Button(this).apply {
                style()
                text = label
                minWidth = 0
                minHeight = dp(76)
                textSize = 14f
                setPadding(dp(5), dp(9), dp(5), dp(9))
                setCompoundDrawablesWithIntrinsicBounds(0, icon, 0, 0)
                compoundDrawablePadding = dp(5)
                setOnClickListener {
                    changeSelection {
                        exclusive.forEach { it.isChecked = false }
                        document.isChecked = false
                        devices.forEach { it.isChecked = it in selected }
                        selected.forEach { it.isChecked = true }
                    }
                }
            }
            profiles[option] = selected.toSet()
            val line = presets.getChildAt(presets.childCount - 1) as LinearLayout
            line.addView(option, LinearLayout.LayoutParams(0, -1, 1f)
                .apply { setMargins(dp(3), dp(3), dp(3), dp(3)) })
        }
        preset("Microphone only", R.drawable.ic_mic, audio)
        preset("Call", R.drawable.ic_monitor, video, audio)
        preset("Camera only", R.drawable.ic_camera, video)
        preset("Mouse & keyboard", R.drawable.ic_pointer, touch, keyboard)
        preset("Mic + controls", R.drawable.ic_keyboard, audio, touch, keyboard)
        preset("Speaker", R.drawable.ic_speaker, speaker)
        renderChoices = {
            val chosen = (devices + exclusive).filter { it.isChecked }.toSet()
            profiles.forEach { (option, group) ->
                val on = chosen == group && !document.isChecked
                if (option.tag == on) return@forEach
                option.tag = on
                option.isSelected = on
                option.background = android.graphics.drawable.RippleDrawable(
                    ColorStateList.valueOf(0x3347d6b6),
                    if (on) card(Color.rgb(18, 64, 62), mint) else card(tile, Color.rgb(43, 63, 80)), null)
            }
            summary.text = if (chosen.isEmpty()) "Choose a shortcut or combine devices below."
                else "Selected · " + chosen.joinToString(" + ") {
                    if (it == video && document.isChecked) "Document" else it.text.toString()
                }
        }
        devices.filter { it != video && it != geo }.forEach { device ->
            device.setOnCheckedChangeListener { _, _ -> refreshChoices() }
        }
        refreshChoices()
        clearSelection = {
            changeSelection {
                (devices + exclusive).forEach { it.isChecked = false }
                front.isChecked = false
            }
        }
        // Only the Studio build declares this private Flutter activity.
        val picker = android.content.Intent().setClassName(this, "ai.hassanraza.pocketbridge.StudioPicker")
        if (picker.resolveActivityInfo(packageManager, 0) != null) {
            val tools = devices + exclusive
            fun mask(test: (Switch) -> Boolean) = tools.foldIndexed(0) { index, bits, item ->
                if (test(item)) bits or (1 shl index) else bits
            }
            fun available() = mask { it.visibility != View.GONE }
            applyTools = { bits ->
                val valid = bits >= 0 && (bits and available()) == bits &&
                    ((bits ushr devices.size) == 0 || Integer.bitCount(bits) == 1)
                if (valid && !sharing) {
                    changeSelection {
                        // Switch out of an exclusive mode before enabling any other tool.
                        exclusive.forEachIndexed { i, item ->
                            if ((bits and (1 shl (devices.size + i))) == 0) item.isChecked = false
                        }
                        tools.forEachIndexed { i, item -> item.isChecked = (bits and (1 shl i)) != 0 }
                    }
                    status.text = if (bits == 0) "Choose devices to share" else "Selection ready · Review and tap Start sharing"
                }
            }
            val open = Button(this).apply {
                style(icon = R.drawable.ic_monitor)
                text = "Open device picker"
                setOnClickListener {
                    if (sharing || pickingTools || pending != null || choosing) return@setOnClickListener
                    pickingTools = true
                    runCatching {
                        toolsResult.launch(picker.putExtra("mask", mask { it.isChecked })
                            .putExtra("available", available()).putExtra("paired", standby))
                    }.onFailure {
                        pickingTools = false
                        status.text = "Use the device switches below."
                    }
                }
            }
            settings.addView(open, settings.indexOfChild(presets))
        }
        val start = Button(this).apply {
            style(primary = true)
            text = "Start sharing"
            setOnClickListener {
                getSystemService(InputMethodManager::class.java)?.hideSoftInputFromWindow(code.windowToken, 0)
                cancelProbe()
                val selection = Selection(video.isChecked, front.isChecked, audio.isChecked, motion.isChecked, touch.isChecked,
                    geo.isChecked, precise.isChecked && geo.isChecked, battery.isChecked,
                    video.isChecked && hd.isChecked, speaker.isChecked,
                    when {
                        game.isChecked -> "game"
                        tablet.isChecked -> "tablet"
                        slides.isChecked -> "slides"
                        mediaKeys.isChecked -> "media"
                        else -> null
                    },
                    light.isChecked, proximity.isChecked, keyboard.isChecked, radioMode.isChecked, video.isChecked && document.isChecked,
                    screenMode.isChecked, fileMode.isChecked)
                if (choosing) status.text = "Wait for file selection to finish"
                else if (peer == null) status.text = "Scan the computer QR first"
                else if (!standby && peer?.invitation == null && !normalizedCode().matches(Regex("[a-f0-9]{16}")))
                    promptCode()
                else if (!selection.exchange && !selection.display && !selection.radios && !selection.hasReadings && !selection.touch && !selection.keyboard && !selection.speaker && selection.controller == null)
                    promptDevice(video)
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
                        status.text = "Allow the requested permissions to start sharing."
                        pending = selection
                        permission.launch(needed.toTypedArray())
                    }
                }
            }
        }
        root.addView(start)
        startButton = start
        playbackPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
        }
        sensorsPanel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        content.addView(sensorsPanel)
        content.addView(playbackPanel)
        playbackPanel.addView(heading("PC AUDIO   /   PLAYBACK VOLUME"))
        volume = SeekBar(this).apply {
            max = 100
            progress = 50
            contentDescription = "Playback volume"
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                    phoneAudio?.volume(value)
                }
                override fun onStartTrackingTouch(bar: SeekBar) {}
                override fun onStopTrackingTouch(bar: SeekBar) {}
            })
        }
        playbackPanel.addView(volume)
        bluetoothOutput = Switch(this).apply {
            text = "Use connected Bluetooth audio"
            setOnCheckedChangeListener { _, _ ->
                if (phoneAudio?.playing == true) {
                    phoneAudio?.mute()
                    sound.text = "Enable sound"
                }
                if (phoneAudio != null) status.text = if (bluetoothOutput.isChecked)
                    "Select one Bluetooth headset or speaker in Android, then enable sound."
                    else "Enable sound to use the default Android output."
            }
        }
        playbackPanel.addView(bluetoothOutput)
        sound = Button(this).apply {
            style(primary = true)
            text = "Enable sound"
            setOnClickListener {
                val player = phoneAudio ?: return@setOnClickListener
                if (player.playing) {
                    player.mute()
                    text = "Enable sound"
                    status.text = "PC audio muted"
                } else if (player.enable(bluetoothOutput.isChecked)) {
                    text = "Mute"
                    status.text = if (bluetoothOutput.isChecked) "Checking Bluetooth output…" else "PC audio enabled"
                } else status.text = if (bluetoothOutput.isChecked)
                    "Connect one Bluetooth audio device in Android first. Playback muted."
                    else "Audio busy. Try enabling sound again."
            }
        }
        playbackPanel.addView(sound)
        padStatus = TextView(this).apply {
            row()
            visibility = View.GONE
            setTextColor(mint)
            setPadding(dp(14), dp(12), dp(14), dp(12))
            textSize = 16f
            background = card(Color.rgb(18, 52, 56), Color.rgb(47, 108, 102))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        content.addView(padStatus, 1)
        pad = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
        }
        controller = ControllerPanel(this) { connection?.report(it) }
        content.addView(controller)
        var speed = 1.5f
        var scrolling = false
        var scrollY = 0f
        var lastScroll = 0L
        var px = 0f
        var py = 0f
        var originX = 0f
        var originY = 0f
        var moved = false
        var multi = false
        var dragging = false
        var secondX = 0f
        var secondY = 0f
        val slop = android.view.ViewConfiguration.get(this).scaledTouchSlop.toFloat()
        val hint = "Tap to click  ·  Hold to drag\nTwo fingers to scroll or right-click"
        val repeatDrag = object : Runnable {
            override fun run() {
                if (!dragging) return
                connection?.pointer(Pad.renew())
                trackpad.postDelayed(this, 120)
            }
        }
        val beginDrag = Runnable {
            if (!moved && !multi && connection?.inputProtocol == true && pad.isShown) {
                dragging = true
                trackpad.text = "Dragging · Lift to release"
                trackpad.performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS)
                connection?.pointer(Pad.drag())
                trackpad.postDelayed(repeatDrag, 120)
            }
        }
        val motionBuffer = PointerMotion()
        var scheduled = false
        val flushMotion = Runnable {
            scheduled = false
            motionBuffer.take()?.let { connection?.pointer(it) }
        }
        releasePointer = {
            trackpad.removeCallbacks(flushMotion)
            scheduled = false
            motionBuffer.clear()
            trackpad.removeCallbacks(beginDrag)
            trackpad.removeCallbacks(repeatDrag)
            if (dragging) connection?.pointer(Pad.release())
            dragging = false
            trackpad.text = if (connection?.inputProtocol == true) hint else
                "Tap to click · Two fingers to scroll or right-click"
        }
        trackpad = TextView(this).apply {
            text = hint
            contentDescription = "PC touchpad"
            setTextColor(Color.rgb(184, 226, 224))
            gravity = Gravity.CENTER
            background = card(Color.rgb(33, 55, 71))
            setOnTouchListener { view, event ->
                when (event.actionMasked) {
                    MotionEvent.ACTION_DOWN -> {
                        view.parent.requestDisallowInterceptTouchEvent(true)
                        releasePointer()
                        originX = event.x
                        originY = event.y
                        px = event.x
                        py = event.y
                        scrolling = false
                        multi = false
                        moved = false
                        view.postDelayed(beginDrag, android.view.ViewConfiguration.getLongPressTimeout().toLong())
                    }
                    MotionEvent.ACTION_POINTER_DOWN -> {
                        if (dragging || event.pointerCount > 2) moved = true
                        releasePointer()
                        scrolling = true
                        multi = true
                        secondX = event.getX(1)
                        secondY = event.getY(1)
                        scrollY = (event.getY(0) + secondY) / 2
                    }
                    MotionEvent.ACTION_MOVE -> {
                        if (!moved && (kotlin.math.abs(event.x - originX) > slop ||
                            kotlin.math.abs(event.y - originY) > slop || (multi && event.pointerCount > 1 &&
                            (kotlin.math.abs(event.getX(1) - secondX) > slop ||
                             kotlin.math.abs(event.getY(1) - secondY) > slop)))) {
                            moved = true
                            view.removeCallbacks(beginDrag)
                        }
                        if (scrolling && event.pointerCount == 2) {
                            val currentY = (event.getY(0) + event.getY(1)) / 2
                            if (kotlin.math.abs(currentY - scrollY) >= dp(20) && event.eventTime - lastScroll >= 90) {
                                connection?.pointer(Pad.scroll(currentY < scrollY))
                                lastScroll = event.eventTime
                                scrollY = currentY
                            }
                        } else if (!scrolling && (dragging || moved) && event.pointerCount == 1) {
                            motionBuffer.add((event.x - px) * speed / density, (event.y - py) * speed / density)
                            if (!scheduled) {
                                scheduled = true
                                view.postOnAnimation(flushMotion)
                            }
                            px = event.x
                            py = event.y
                        }
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                        if (event.actionMasked == MotionEvent.ACTION_UP && scheduled) flushMotion.run()
                        if (event.actionMasked == MotionEvent.ACTION_UP && !dragging && !moved &&
                            event.eventTime - event.downTime < 400L) connection?.pointer(Pad.click(multi))
                        releasePointer()
                        view.parent.requestDisallowInterceptTouchEvent(false)
                    }
                }
                true
            }
        }
        pad.addView(trackpad, LinearLayout.LayoutParams(-1, dp(186)))
        fun row(parent: LinearLayout, first: String, second: String, action: (Boolean) -> ByteArray) {
            val buttons = LinearLayout(this)
            listOf(first, second).forEachIndexed { index, label ->
                buttons.addView(Button(this).apply {
                    isAllCaps = false
                    text = label
                    setOnClickListener { connection?.pointer(action(index == 1)) }
                }, LinearLayout.LayoutParams(0, -2, 1f))
            }
            parent.addView(buttons)
        }
        row(pad, "Left click", "Right click", Pad::click)
        content.addView(pad)
        typingArea = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        content.addView(typingArea)
        pointerOptions = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        content.addView(pointerOptions)
        row(pointerOptions, "Scroll up", "Scroll down") { down -> Pad.scroll(!down) }
        pointerOptions.addView(heading("POINTER SPEED"))
        pointerOptions.addView(SeekBar(this).apply {
            contentDescription = "Pointer speed"
            max = 10
            progress = 4
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                    speed = .5f + .25f * value
                }
                override fun onStartTrackingTouch(bar: SeekBar) {}
                override fun onStopTrackingTouch(bar: SeekBar) {}
            })
        })
        preview = PreviewView(this).apply { visibility = View.GONE }
        content.addView(preview, LinearLayout.LayoutParams(-1, gap * 12))
        content.addView(TextView(this).apply {
            text = "Background mode keeps sharing active. Disconnect to end the session."
            setPadding(0, gap, 0, gap)
            setTextColor(muted)
        })
        SharingService.resumeCall { finishSession("Disconnected") }?.let { call ->
            connection = call.link
            peer = call.target
            capture = call.capture
            currentChoice = call.selection
            call.link.attach(::finishSession, ::showPointer)
            call.capture.attach(preview)
            inService = true
            minimize.isEnabled = true
            sharing = true
            settings.visibility = View.GONE
            startButton.visibility = View.GONE
            disconnectButton.visibility = View.VISIBLE
            stopButton.visibility = View.VISIBLE
            if (call.selection.video) preview.visibility = View.VISIBLE
            if (call.link.deskProtocol) desk(call.link, call.target)
            status.text = "Sharing with " + call.target.address + "\n" + listOfNotNull(
                "Camera".takeIf { call.selection.video }, "Microphone".takeIf { call.selection.mic }).joinToString(" · ")
        }
    }

    private fun normalizedCode() = code.text.toString().filterNot { it.isWhitespace() }.lowercase()

    private fun listen() {
        if (listener != null || !lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) return
        if (!trusted.saved) return
        val key = trusted.read() ?: run {
            forget.visibility = View.GONE
            status.text = "Saved pairing unavailable. Scan your PC again."
            return
        }
        val discovery = Tether(key)
        listener = discovery
        discovery.listen { target, proof ->
            runOnUiThread {
                if (listener === discovery && !choosing && savingFile == null && connection == null && pending == null && !manual &&
                    paused?.sameReceiver(target) != true &&
                    lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED)) {
                    paused = null
                    peer = target
                    connect(null, proof)
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        if (inService && !SharingService.available(this)) finishSession("Notifications disabled · Disconnected")
        if (trusted.saved && peer == null && paused == null) status.text = "Waiting for your trusted PC · Enable USB tethering"
        listen()
    }

    private fun share(selection: Selection) {
        val target = peer ?: return
        val active = connection ?: return
        standby = false
        sharing = true
        currentChoice = selection
        updateService(selection)
        stopButton.visibility = View.VISIBLE
        stopButton.text = "Stop sharing"
        disconnectButton.visibility = if (active.canSwitch) View.VISIBLE else View.GONE
        scroller.scrollTo(0, 0)
        settings.visibility = View.GONE
        startButton.visibility = View.GONE
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (selection.exchange) {
            val session = FileExchange(this, sensorsPanel, active, chosenFile, { status.text = it }) { name, handle ->
                savingFile = handle
                finishSession("Choose a new destination")
                runCatching { saveDocument.launch(name) }.onFailure {
                    handle.close()
                    savingFile = null
                    status.text = "Save unavailable. Temporary copy discarded."
                }
            }
            if (!active.startExchange(session)) {
                session.stop()
                finishSession("Files and text needs a matching Linux app.")
            }
            return
        }
        if (selection.display) {
            val viewer = MonitorView(this) { stopSharing() }
            monitor = viewer
            if (!active.requestDisplay(viewer)) {
                finishSession("Extended display needs a matching Linux desktop app.")
                return
            }
            status.text = "Approve a new monitor on Linux · View only"
            return
        }
        if (selection.radios) {
            val session = PhoneRadios(this, active::radio, { nearby.launch(it) }) { status.text = it }
            if (!active.startRadios(session::command)) {
                finishSession("Phone radios need a matching Linux desktop app.")
                return
            }
            radios = session
            session.start(active.hotspotProtocol)
            sensorsPanel.addView(Button(this).apply {
                text = "Stop sharing and open wireless settings"
                setOnClickListener {
                    finishSession("Stopped")
                    runCatching { startActivity(android.content.Intent(android.provider.Settings.ACTION_WIRELESS_SETTINGS)) }
                        .onFailure { status.text = "Open Hotspot and tethering in Android Settings." }
                }
            })
            return
        }
        if (selection.controller == "slides" || selection.controller == "media") {
            val mode = requireNotNull(selection.controller)
            if (!active.buttonProtocol) {
                finishSession("Remotes need a matching Linux app.")
                return
            }
            status.text = "Approve ${if (mode == "slides") "slides" else "media keys"} on Linux"
            active.inputProgress = { if (it == "opening") status.text = "Confirm the Linux system dialog if shown" }
            active.inputProblem = { stopSharing(it) }
            active.requestController(mode) { remoteButtons(mode, active) }
            return
        }
        if (selection.controller != null) {
            val name = if (selection.controller == "game") "Gamepad" else "Drawing tablet"
            status.text = "$name · Approve control on the Linux desktop"
            active.inputProgress = {
                if (it == "opening") status.text = "$name · Confirm the Linux system prompt if shown"
            }
            active.inputProblem = { stopSharing(it) }
            active.requestController(selection.controller) {
                status.text = "$name enabled"
                controller.begin(selection.controller)
            }
            return
        }
        if (selection.speaker) {
            status.text = "Approve phone speaker on the Linux desktop"
            active.requestSpeaker {
                status.text = "Route PC audio to PocketBridge Phone"
                playbackPanel.visibility = View.VISIBLE
                sound.text = "Enable sound"
                volume.progress = 50
                PhoneAudio(this, { sound.text = "Enable sound" }, {
                    finishSession("Unable to play PC audio")
                }, { status.text = it }).also { phoneAudio = it }
            }
            return
        }
        if (selection.document && !active.documents) {
            finishSession("Document camera needs a matching Linux desktop app.")
            return
        }
        active.announceCall(selection.video, selection.mic)
        if (selection.document) active.pageStatus(false)
        val prefix = if (target.usb) "Sharing over USB" else "Sharing with " + target.address
        val media = listOfNotNull(
            (if (selection.hd) "Camera 720p" else "Camera 480p").takeIf { selection.video },
            "Microphone".takeIf { selection.mic })
        val names = linkedMapOf<String, String>()
        if (selection.motion) names["motion"] = "motion"
        if (selection.geo) names["location"] = if (selection.precise &&
            checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED)
            "GPS" else "approximate location"
        if (selection.battery) names["battery"] = "battery"
        if (selection.light) names["light"] = "ambient light"
        if (selection.proximity) names["proximity"] = "proximity"
        fun refresh() {
            val enabled = media + names.values
            status.text = prefix + "\n" + if (enabled.isEmpty()) "Paired with PC" else enabled.joinToString(" · ")
        }
        refresh()
        val controls = mutableMapOf<String, Button>()
        if (active.sensorProtocol) for ((kind, label) in names) {
            val button = Button(this).apply {
                text = "Stop $label"
                setOnClickListener { capture?.stopSensor(kind) }
            }
            controls[kind] = button
            sensorsPanel.addView(button)
        }
        if (selection.touch || selection.keyboard) {
            val control = if (!selection.keyboard) "touchpad" else if (selection.touch) "mouse and keyboard" else "keyboard"
            padStatus.visibility = View.VISIBLE
            val pending = "Paired · On your PC, choose Allow $control"
            padStatus.text = pending
            active.inputProgress = { phase ->
                val label = if (phase == "opening") "Linux is enabling $control. Confirm the system dialog if shown." else pending
                if (padStatus.text != label) padStatus.text = label
            }
            active.inputProblem = { reason ->
                releasePointer()
                pad.visibility = View.GONE
                pointerOptions.visibility = View.GONE
                typing?.clearDraft()
                typing = null
                typingArea.removeAllViews()
                if (media.isEmpty() && names.isEmpty()) stopSharing(reason)
                else {
                    refresh()
                    padStatus.text = "$reason · Other devices are still sharing."
                }
            }
        }
        if (selection.keyboard) {
            if (!active.inputProtocol) {
                finishSession("Keyboard needs the matching Linux desktop app. Update the PC and reconnect.")
                return
            }
            val name = if (selection.touch) "Mouse and keyboard" else "Keyboard"
            active.requestController(if (selection.touch) "remote" else "keys") {
                padStatus.text = "$name enabled"
                if (selection.touch) {
                    releasePointer()
                    pad.visibility = View.VISIBLE
                    pointerOptions.visibility = View.VISIBLE
                }
                typing = TypingPanel(this, active).also { typingArea.addView(it) }
                padStatus.post { padStatus.requestRectangleOnScreen(
                    android.graphics.Rect(0, 0, padStatus.width, padStatus.height)) }
            }
        }
        if (active.deskProtocol && (selection.video || selection.mic)) desk(active, target)
        if (selection.video) preview.visibility = View.VISIBLE
        if (selection.hasReadings) {
            capture = Capture(this, preview, active) { kind, byUser ->
                val label = names.remove(kind)
                controls[kind]?.apply {
                    isEnabled = false
                    text = if (byUser) "$label stopped" else "$label unavailable"
                }
                refresh()
                if (!byUser) Toast.makeText(this, "$label unavailable", Toast.LENGTH_SHORT).show()
            }.also { it.start(selection) }
            if (selection.document) capture?.let { showDocument(it) }
        }
        if (selection.touch && !selection.keyboard) {
            active.requestPointer()
        }
    }

    private fun desk(link: Link, target: Peer) {
        val power = getSystemService(android.os.BatteryManager::class.java)
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
        }
        val clock = TextClock(this).apply {
            textSize = 42f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
        }
        val batteryText = TextView(this).apply {
            textSize = 16f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
        }
        val health = TextView(this).apply {
            textSize = 17f
            gravity = Gravity.CENTER
            setTextColor(Color.rgb(123, 234, 207))
            contentDescription = "Linux call health"
        }
        val path = when {
            target.tether -> "USB tether"
            target.usb -> "USB tunnel"
            else -> "Local network"
        }
        val toggle = Button(this).apply { text = "Show desk view" }
        panel.addView(clock)
        panel.addView(batteryText)
        panel.addView(health)
        sensorsPanel.addView(toggle, 0)
        sensorsPanel.addView(panel, 1)
        var last = 0L
        var video = -3
        var audio = -3
        var sent = -2000L
        val refresh = object : Runnable {
            override fun run() {
                if (panel.visibility != View.VISIBLE || link !== connection) return
                val now = android.os.SystemClock.elapsedRealtime()
                val level = power?.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY) ?: -1
                batteryText.text = "$path · " + DeskStats.power(level, power?.isCharging == true)
                health.text = DeskStats.readings(video, audio, now - last)
                if (now - sent >= 1900) {
                    sent = now
                    link.checkDesk()
                }
                deskHandler.postDelayed(this, 1000)
            }
        }
        toggle.setOnClickListener {
            val open = panel.visibility != View.VISIBLE
            deskHandler.removeCallbacks(refresh)
            panel.visibility = if (open) View.VISIBLE else View.GONE
            toggle.text = if (open) "Hide desk view" else "Show desk view"
            if (open) {
                last = android.os.SystemClock.elapsedRealtime()
                video = -3
                audio = -3
                link.health = { cameraRate, micRate ->
                    video = cameraRate
                    audio = micRate
                    last = android.os.SystemClock.elapsedRealtime()
                    health.text = DeskStats.readings(video, audio, 0)
                }
                refresh.run()
            } else link.health = null
        }
    }

    private fun remoteButtons(mode: String, link: Link) {
        val deck = mode == "slides"
        status.text = if (deck) "Slide remote ready · Focus your slide show on Linux" else "Media remote ready"
        val commands = if (deck) listOf("Next slide", "Previous slide", "Blank screen", "Exit show")
                       else listOf("Play or pause", "Previous track", "Next track", "Stop playback")
        commands.forEachIndexed { index, name ->
            val button = Button(this).apply {
                text = name
                textSize = if (index == 0) 24f else 18f
                minHeight = ((if (index == 0) 116 else 68) * resources.displayMetrics.density).toInt()
                setOnClickListener {
                    val accepted = link.button(index + if (deck) 0 else 16) {
                        status.text = "$name · Key sent"
                    }
                    if (!accepted) status.text = "Wait before pressing another button"
                }
            }
            sensorsPanel.addView(button)
        }
        if (deck) sensorsPanel.addView(TextView(this).apply {
            text = "Blank sends B. Exit sends Escape. The focused app receives each key."
            setTextColor(Color.WHITE)
        })
    }

    private fun showDocument(camera: Capture) {
        val page = camera.pages ?: return
        val info = TextView(this).apply {
            text = "Document live · Check the crop on the PC"
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
        }
        sensorsPanel.addView(info)
        fun row() = LinearLayout(this).also { sensorsPanel.addView(it) }
        fun action(parent: LinearLayout, title: String, run: (Button) -> Unit): Button {
            val button = Button(this).apply {
                text = title
                textSize = 14f
                setOnClickListener { run(this) }
            }
            parent.addView(button, LinearLayout.LayoutParams(0, -2, 1f))
            return button
        }
        val frame = row()
        val rotate = action(frame, "Rotate") { it.text = "Rotate · ${page.rotate()}°" }
        val crop = action(frame, "Crop · 1×") { it.text = "Crop · ${page.zoom()}×" }
        val optics = row()
        var light = false
        var locked = false
        action(optics, "Torch") { button ->
            button.isEnabled = false
            camera.torch(!light) { ok ->
                button.isEnabled = true
                if (ok) light = !light
                else Toast.makeText(this, "Torch unavailable", Toast.LENGTH_SHORT).show()
                button.text = if (light) "Torch off" else "Torch"
            }
        }
        action(optics, "Lock focus") { button ->
            button.isEnabled = false
            camera.focus(!locked) { ok ->
                button.isEnabled = true
                if (ok) locked = !locked
                else Toast.makeText(this, "Focus unavailable", Toast.LENGTH_SHORT).show()
                button.text = if (locked) "Auto focus" else "Lock focus"
            }
        }
        var held = false
        action(row(), "Freeze page") { button ->
            if (page.hold(!held)) {
                held = !held
                button.text = if (held) "Resume live page" else "Freeze page"
                rotate.isEnabled = !held
                crop.isEnabled = !held
                info.text = if (held) "PC page frozen · Phone camera still live" else "Document live"
            } else info.text = "Wait for the camera and try again"
        }
    }

    private fun connect(selection: Selection?, proof: String? = null) {
        val target = peer ?: return
        if (!lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) {
            status.text = "Return to PocketBridge and tap Start sharing again."
            return
        }
        if (standby && selection != null) {
            if (connection?.beginSharing() == true) share(selection)
            else finishSession("USB tether lost")
            return
        }
        if (connection != null || confirmation.busy) return
        if (proof == null && target.tether && remember.isChecked && confirmSave.isChecked) {
            val entered = normalizedCode()
            startButton.isEnabled = false
            status.text = "Confirm saving this PC on your phone"
            confirmation.ask(target, { peer }) { accepted ->
                startButton.isEnabled = true
                if (accepted && lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED) &&
                    connection == null && remember.isChecked && confirmSave.isChecked &&
                    peer === target && entered == normalizedCode()) {
                    openLink(target, selection, null)
                } else {
                    status.text = "Save not confirmed. Check strong biometrics or turn off automatic reconnect."
                }
            }
            return
        }
        openLink(target, selection, proof)
    }

    private fun showPointer(granted: Boolean) {
        releasePointer()
        pad.visibility = if (granted) View.VISIBLE else View.GONE
        pointerOptions.visibility = pad.visibility
        padStatus.text = if (granted) "Pointer control enabled" else "Pointer control unavailable"
        if (!granted && currentChoice?.hasReadings != true) stopSharing("Touchpad disabled, denied or revoked")
    }

    private fun openLink(target: Peer, selection: Selection?, proof: String?) {
        automatic = proof != null
        startButton.visibility = View.GONE
        settings.visibility = View.GONE
        stopButton.visibility = View.GONE
        disconnectButton.visibility = View.VISIBLE
        status.text = if (target.usb) "Checking USB connection…" else "Connecting to " + target.address
        val enroll = proof == null && target.tether && remember.isChecked
        val credential = proof ?: (if (enroll) "enroll:" else "") +
            (target.invitation?.let { "scan:$it" } ?: normalizedCode())
        try {
            val link = Link(target, credential, {
                if (selection == null) {
                    standby = true
                    pairing.visibility = View.GONE
                    settings.visibility = View.VISIBLE
                    startButton.visibility = View.VISIBLE
                    status.text = "Tether connected · Nothing shared yet"
                } else share(selection)
            }, ::finishSession, { key ->
                val saved = trusted.remember(key)
                forget.visibility = if (saved) View.VISIBLE else View.GONE
                if (!saved) android.widget.Toast.makeText(this,
                    "Could not save the pairing. Scan again next time.", android.widget.Toast.LENGTH_LONG).show()
                listener?.stop()
                listener = null
                remember.isChecked = false
                listen()
            }, ::showPointer)
            connection = link
            code.text.clear()
            pairing.visibility = View.GONE
            link.compare = { number ->
                status.text = "Match on PC  ·  $number\nApprove on your PC only if both numbers match."
            }
            link.connect()
        } catch (_: Exception) { finishSession("Unable to start the secure connection") }
    }

    private fun stopSharing(reason: String = "Stopped") {
        val active = connection ?: return
        if (!sharing || !active.canSwitch) return finishSession(reason)
        sharing = false
        stopButton.visibility = View.GONE
        status.text = "Stopping devices…"
        clearTools()
        clearSelection()
        currentChoice = null
        if (inService) updateService(null)
        active.pauseSharing {
            if (active === connection) {
                standby = true
                pairing.visibility = View.GONE
                settings.visibility = View.VISIBLE
                startButton.visibility = View.VISIBLE
                scroller.scrollTo(0, 0)
                status.text = "$reason · Still connected\nPick another tool. Disconnects after 30 min idle."
            }
        }
    }

    private fun finishSession(reason: String) {
        if (inService) SharingService.end(this)
        inService = false
        minimize.isEnabled = false
        currentChoice = null
        cancelProbe()
        if (reason == "Stopped" || reason.startsWith("Disconnected") || reason == "Computer stopped sharing") {
            paused = peer?.takeIf { it.tether && trusted.saved }
        }
        if (peer?.invitation != null || automatic || (sharing && peer?.tether == true && trusted.saved)) {
            manual = false
            peer = null
            remember.visibility = View.GONE
        }
        standby = false
        automatic = false
        sharing = false
        pairing.visibility = View.VISIBLE
        code.visibility = View.VISIBLE
        clearTools()
        connection?.stop()
        connection = null
        disconnectButton.visibility = View.GONE
        stopButton.visibility = View.GONE
        startButton.visibility = View.VISIBLE
        settings.visibility = View.VISIBLE
        status.text = if (paused != null) "$reason · Replug or reopen the app to reconnect"
            else reason + (peer?.let { "\n" + description(it) } ?: "")
    }

    private fun clearTools() {
        releasePointer()
        typing?.clearDraft()
        typing = null
        typingArea.removeAllViews()
        monitor?.close()
        monitor = null
        screenMode.isChecked = false
        fileMode.isChecked = false
        radios?.stop()
        radios = null
        radioMode.isChecked = false
        capture?.stop()
        capture = null
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        preview.visibility = View.GONE
        pad.visibility = View.GONE
        pointerOptions.visibility = View.GONE
        padStatus.visibility = View.GONE
        phoneAudio = null
        bluetoothOutput.isChecked = false
        playbackPanel.visibility = View.GONE
        controller.end()
        slides.isChecked = false
        mediaKeys.isChecked = false
        game.isChecked = false
        tablet.isChecked = false
        speaker.isChecked = false
        touch.isChecked = false
        keyboard.isChecked = false
        geo.isChecked = false
        deskHandler.removeCallbacksAndMessages(null)
        sensorsPanel.removeAllViews()
        motion.isChecked = false
        light.isChecked = false
        proximity.isChecked = false
        battery.isChecked = false
    }

    override fun onStop() {
        confirmation.cancel()
        startButton.isEnabled = true
        cancelProbe()
        listener?.stop()
        listener = null
        paused = null
        pending = null
        code.text.clear()
        if (connection != null) {
            if (!inService && !(pickingTools && standby && !sharing)) finishSession("Sharing stopped")
            else {
                releasePointer()
                controller.neutral()
            }
        }
        super.onStop()
    }
}
