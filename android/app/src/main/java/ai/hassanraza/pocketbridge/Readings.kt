package ai.hassanraza.pocketbridge

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.BatteryManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock

/** Only active while this foreground session owns the socket. */
class Readings(private val context: Context, private val link: Link, private val unavailable: (String) -> Unit) : LocationListener {
    private val handler = Handler(Looper.getMainLooper())
    private var provider: LocationManager? = null
    private var precise = false
    private var stopped = false

    fun start(selection: Selection) {
        if (selection.geo) {
            if (context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)
                != PackageManager.PERMISSION_GRANTED) unavailable("location")
            else {
                precise = selection.precise && context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) ==
                    PackageManager.PERMISSION_GRANTED
                val manager = requireNotNull(context.getSystemService(LocationManager::class.java))
                val source = if (precise) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
                if (!manager.isProviderEnabled(source)) {
                    unavailable("location")
                } else {
                    provider = manager
                    try {
                        manager.requestLocationUpdates(source, 3000L, 0f, this, Looper.getMainLooper())
                    } catch (_: SecurityException) { unavailable("location") }
                }
            }
        }
        if (selection.battery) {
            val power = requireNotNull(context.getSystemService(BatteryManager::class.java))
            handler.post(object : Runnable {
                override fun run() {
                    if (stopped) return
                    val level = power.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                    if (level !in 0..100) {
                        unavailable("battery")
                        return
                    }
                    link.send(Telemetry.battery(level, power.isCharging))
                    handler.postDelayed(this, 15000)
                }
            })
        }
    }

    override fun onLocationChanged(fix: Location) {
        if (stopped || provider == null || !fix.hasAccuracy()) return
        if (SystemClock.elapsedRealtimeNanos() - fix.elapsedRealtimeNanos > 60000000000L) return
        try {
            link.send(Telemetry.location(fix.latitude, fix.longitude, fix.accuracy.toDouble(), precise))
        } catch (_: IllegalArgumentException) {
            unavailable("location")
        }
    }

    override fun onProviderDisabled(name: String) {
        if (!stopped && provider != null) unavailable("location")
    }
    override fun onProviderEnabled(name: String) = Unit
    @Deprecated("Legacy listener callback")
    override fun onStatusChanged(name: String?, status: Int, extras: Bundle?) = Unit

    fun stop() {
        stopped = true
        stopSensor("location")
        stopSensor("battery")
    }

    fun stopSensor(kind: String) {
        if (kind == "battery") handler.removeCallbacksAndMessages(null)
        if (kind != "location") return
        try { provider?.removeUpdates(this) } catch (_: SecurityException) { /* permission revoked */ }
        provider = null
    }
}
