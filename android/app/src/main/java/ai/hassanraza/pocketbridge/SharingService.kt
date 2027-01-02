package ai.hassanraza.pocketbridge

import android.app.*
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder

/** Only an explicit foreground action can start background sharing. No restart after process death. */
class SharingService : Service() {
    internal data class Call(val link: Link, val target: Peer, val capture: Capture, val selection: Selection)

    companion object {
        private const val CHANNEL = "active_sharing"
        private const val ID = 1843
        private var generation = 0
        private var selected: Selection? = null
        private var stopAction: (() -> Unit)? = null
        private var detached: Call? = null
        private var running: SharingService? = null

        internal fun available(context: Context): Boolean {
            val manager = context.getSystemService(NotificationManager::class.java) ?: return false
            return manager.areNotificationsEnabled() &&
                manager.getNotificationChannel(CHANNEL)?.importance != NotificationManager.IMPORTANCE_NONE
        }

        internal fun start(context: Context, selection: Selection?, stop: () -> Unit): Boolean {
            if (!available(context)) return false
            generation++
            selected = selection
            stopAction = stop
            return try {
                val service = running
                if (service == null) context.startForegroundService(Intent(context, SharingService::class.java))
                else service.display()
                true
            } catch (_: RuntimeException) {
                end(context)
                false
            }
        }

        internal fun end(context: Context) {
            stopAction = null
            detached = null
            selected = null
            running = null
            context.stopService(Intent(context, SharingService::class.java))
        }

        internal fun leaveCall(context: Context, call: Call) {
            val app = context.applicationContext
            detached = call
            call.capture.detach()
            call.link.detach {
                if (detached === call) {
                    call.capture.stop()
                    call.link.stop()
                    end(app)
                }
            }
            stopAction = { call.link.fail("Disconnected") }
        }

        internal fun resumeCall(stop: () -> Unit): Call? {
            val call = detached ?: return null
            detached = null
            stopAction = stop
            return call
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "disconnect") {
            if (intent.getIntExtra("generation", -1) == generation) stopAction?.invoke()
            if (stopAction == null) stopSelf()
            return START_NOT_STICKY
        }
        if (stopAction == null) {
            stopSelf()
            return START_NOT_STICKY
        }
        running = this
        try {
            display()
        } catch (_: RuntimeException) {
            stopAction?.invoke()
            stopSelf()
        }
        return START_NOT_STICKY
    }

    private fun display() {
        val channels = requireNotNull(getSystemService(NotificationManager::class.java))
        channels.createNotificationChannel(NotificationChannel(CHANNEL, "Active sharing", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val stop = PendingIntent.getService(this, generation,
            Intent(this, SharingService::class.java).setAction("disconnect").putExtra("generation", generation),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val s = selected
        val devices = buildList {
            if (s?.mic == true) add("Microphone")
            if (s?.video == true) add("Camera")
            if (s?.geo == true) add("Location")
            if (s?.speaker == true) add("Speaker")
            if (s?.touch == true || s?.keyboard == true || s?.controller != null) add("Controls")
            if (s?.battery == true || s?.light == true || s?.motion == true || s?.proximity == true) add("Sensors")
        }
        val label = if (s == null) "Connected · No devices sharing" else
            devices.joinToString(" · ").ifEmpty { "Device session active" }
        val note = Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_usb).setContentTitle("PocketBridge · $label")
            .setContentText("Tap to reopen. Disconnect to stop all sharing.")
            .setOngoing(true).setOnlyAlertOnce(true).setContentIntent(open)
            .setDeleteIntent(stop)
            .addAction(Notification.Action.Builder(null, "Disconnect", stop).build())
        if (Build.VERSION.SDK_INT >= 31) note.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
        if (Build.VERSION.SDK_INT >= 29) {
            var types = ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
            if (s?.geo == true) types = types or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
            if (s?.speaker == true) types = types or ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
            if (Build.VERSION.SDK_INT >= 30) {
                if (s?.mic == true) types = types or ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                if (s?.video == true) types = types or ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA
            }
            startForeground(ID, note.build(), types)
        } else startForeground(ID, note.build())
    }

    override fun onDestroy() {
        if (running === this) {
            running = null
            stopAction?.invoke()
        }
        super.onDestroy()
    }
}
