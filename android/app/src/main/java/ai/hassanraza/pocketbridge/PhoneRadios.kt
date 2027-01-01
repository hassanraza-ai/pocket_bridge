package ai.hassanraza.pocketbridge

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.util.UUID

/** Foreground only. Android owns bonding. The only GATT operation is a standard battery read. */
@SuppressLint("MissingPermission")
internal class PhoneRadios(
    private val activity: Activity,
    private val send: (String) -> Unit,
    private val ask: (Array<String>) -> Unit,
    private val status: (String) -> Unit
) {
    private val handler = Handler(Looper.getMainLooper())
    private val permissions = arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
    private val devices = linkedMapOf<String, Pair<String, BluetoothDevice>>()
    private var stopped = false
    private var dialog: AlertDialog? = null
    private var permissionPending = false
    private var operation: String? = null
    private var unwatch: (() -> Unit)? = null
    private var hotspot = "unknown"
    private var scanner: BluetoothLeScanner? = null
    private var listener: ScanCallback? = null
    private var gatt: BluetoothGatt? = null
    private val service = UUID.fromString("0000180f-0000-1000-8000-00805f9b34fb")
    private val level = UUID.fromString("00002a19-0000-1000-8000-00805f9b34fb")
    private val timeout = Runnable { finish(if (listener != null) "done" else "expired") }

    fun start(capability: Boolean) {
        idle()
        if (Build.VERSION.SDK_INT < 36) {
            if (capability) send("report:legacy")
        } else {
            unwatch = runCatching {
                RadioStatus.watch(activity) {
                    if (!stopped) {
                        hotspot = it
                        send("hotspot:$it")
                        if (operation == null) idle()
                    }
                }
            }.getOrNull()
            if (capability) send(if (unwatch == null) "report:unavailable" else "report:listening")
        }
        if (Build.VERSION.SDK_INT < 31 || !activity.packageManager.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE))
            send("unsupported")
    }

    private fun idle() {
        status("Phone radios · Wi-Fi hotspot $hotspot\nRequest Bluetooth access from Linux.")
    }

    fun command(action: String) {
        if (stopped || operation != null) return
        if (Build.VERSION.SDK_INT < 31) return send("unsupported")
        val scanning = action == "scan"
        if (scanning) devices.clear()
        val target = devices[action.removePrefix("read:")]
        if (!scanning && target == null) return send("unavailable")
        operation = action
        val prompt = if (scanning)
            "Share up to eight nearby Bluetooth Low Energy accessory names with your PC for this session?"
        else "Connect to ${target?.first} and send its battery percentage to your PC?"
        dialog = AlertDialog.Builder(activity)
            .setTitle(if (scanning) "Scan for 10 seconds?" else "Read accessory battery?")
            .setMessage(prompt)
            .setPositiveButton("Allow once") { _, _ ->
                if (!stopped && operation == action) {
                    if (permitted()) perform()
                    else {
                        permissionPending = true
                        runCatching { ask(permissions) }.onFailure { finish("denied") }
                    }
                }
            }
            .setNegativeButton("Decline") { _, _ -> finish("denied") }
            .setOnCancelListener { finish("denied") }.show()
        handler.postDelayed(timeout, 30000)
    }

    private fun permitted() = permissions.all {
        activity.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED
    }

    fun permissionResult() {
        if (stopped || !permissionPending || operation == null) return
        permissionPending = false
        if (permitted()) perform() else finish("denied")
    }

    private fun perform() {
        handler.removeCallbacks(timeout)
        handler.postDelayed(timeout, 10000)
        try {
            val adapter = activity.getSystemService(BluetoothManager::class.java)?.adapter
            if (adapter == null || !adapter.isEnabled) return finish("off")
            if (operation == "scan") {
                val source = adapter.bluetoothLeScanner ?: return finish("unavailable")
                scanner = source
                val callback = object : ScanCallback() {
                    override fun onScanFailed(errorCode: Int) {
                        handler.post { if (listener === this) finish("failed") }
                    }
                    override fun onScanResult(callbackType: Int, result: ScanResult) {
                        handler.post {
                            if (listener !== this || stopped) return@post
                            if (!permitted()) return@post finish("denied")
                            if (!result.isConnectable || devices.values.any { it.second == result.device }) return@post
                            val id = UUID.randomUUID().toString().replace("-", "").take(16)
                            val name = Accessory.label(result.scanRecord?.deviceName, devices.size + 1)
                            devices[id] = name to result.device
                            send("device:$id:$name")
                            if (devices.size == 8) finish("done")
                        }
                    }
                }
                listener = callback
                send("scanning")
                status("Scanning Bluetooth accessories…")
                source.startScan(callback)
            } else {
                val device = devices[operation.orEmpty().removePrefix("read:")]?.second ?: return finish("unavailable")
                send("reading")
                status("Reading accessory battery…")
                gatt = device.connectGatt(activity, false, batteryReader(), BluetoothDevice.TRANSPORT_LE)
                if (gatt == null) finish("failed")
            }
        } catch (_: RuntimeException) {
            finish("unavailable")
        }
    }

    private fun batteryReader() = object : BluetoothGattCallback() {
        private fun current(client: BluetoothGatt, task: () -> Unit) {
            handler.post {
                if (client !== gatt || stopped) return@post
                if (!permitted()) return@post finish("denied")
                try { task() } catch (_: RuntimeException) { finish("failed") }
            }
        }

        override fun onConnectionStateChange(client: BluetoothGatt, code: Int, state: Int) {
            current(client) {
                if (code != BluetoothGatt.GATT_SUCCESS || state != BluetoothProfile.STATE_CONNECTED ||
                    !client.discoverServices()) finish("failed")
            }
        }

        override fun onServicesDiscovered(client: BluetoothGatt, code: Int) {
            current(client) {
                val item = client.getService(service)?.getCharacteristic(level)
                if (code != BluetoothGatt.GATT_SUCCESS) finish("failed")
                else if (item == null || (item.properties and BluetoothGattCharacteristic.PROPERTY_READ) == 0)
                    finish("missing")
                else if (!client.readCharacteristic(item)) finish("failed")
            }
        }

        @Deprecated("Android 12 compatibility")
        override fun onCharacteristicRead(client: BluetoothGatt, item: BluetoothGattCharacteristic, code: Int) {
            @Suppress("DEPRECATION")
            onCharacteristicRead(client, item, item.value ?: byteArrayOf(), code)
        }

        override fun onCharacteristicRead(client: BluetoothGatt, item: BluetoothGattCharacteristic,
                                          value: ByteArray, code: Int) {
            val percent = Accessory.battery(value)
            current(client) {
                if (code == BluetoothGatt.GATT_SUCCESS && item.uuid == level && percent != null)
                    finish("battery:$percent")
                else finish("failed")
            }
        }
    }

    private fun finish(report: String) {
        handler.removeCallbacks(timeout)
        dialog?.dismiss()
        dialog = null
        permissionPending = false
        operation = null
        listener?.let { runCatching { scanner?.stopScan(it) } }
        listener = null
        scanner = null
        gatt?.let { runCatching { it.disconnect() }; runCatching { it.close() } }
        gatt = null
        if (!stopped) {
            send(report)
            idle()
        }
    }

    fun stop() {
        stopped = true
        finish("stopped")
        runCatching { unwatch?.invoke() }
        unwatch = null
        devices.clear()
        handler.removeCallbacksAndMessages(null)
    }
}
