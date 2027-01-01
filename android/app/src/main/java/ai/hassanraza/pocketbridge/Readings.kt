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
class Readings(private val context: Context, private val link: Link) : LocationListener {
    private val handler = Handler(Looper.getMainLooper())
    private var provider: LocationManager? = null
    private var precise = false
    private var stopped = false

    fun start(selection: Selection) {
        if (selection.geo) {
            if (context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)
                != PackageManager.PERMISSION_GRANTED) throw SecurityException()
            precise = selection.precise && context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) ==
                PackageManager.PERMISSION_GRANTED
            val manager = requireNotNull(context.getSystemService(LocationManager::class.java))
            val source = if (precise) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
            if (!manager.isProviderEnabled(source)) {
                link.fail("Selected location provider is unavailable")
                return
            }
            provider = manager
            manager.requestLocationUpdates(source, 3000L, 0f, this, Looper.getMainLooper())
        }
        if (selection.battery) {
            val power = requireNotNull(context.getSystemService(BatteryManager::class.java))
            handler.post(object : Runnable {
                override fun run() {
                    if (stopped) return
                    val level = power.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                    if (level !in 0..100) {
                        link.fail("Battery reading unavailable")
                        return
                    }
                    link.send(Telemetry.battery(level, power.isCharging))
                    handler.postDelayed(this, 15000)
                }
            })
        }
    }

    override fun onLocationChanged(fix: Location) {
        if (stopped || !fix.hasAccuracy()) return
        if (SystemClock.elapsedRealtimeNanos() - fix.elapsedRealtimeNanos > 60000000000L) return
        try {
            link.send(Telemetry.location(fix.latitude, fix.longitude, fix.accuracy.toDouble(), precise))
        } catch (_: IllegalArgumentException) {
            link.fail("Invalid coordinates")
        }
    }

    override fun onProviderDisabled(name: String) {
        if (!stopped) link.fail("Location disabled")
    }
    override fun onProviderEnabled(name: String) = Unit
    @Deprecated("Legacy listener callback")
    override fun onStatusChanged(name: String?, status: Int, extras: Bundle?) = Unit

    fun stop() {
        stopped = true
        handler.removeCallbacksAndMessages(null)
        try { provider?.removeUpdates(this) } catch (_: SecurityException) { /* permission revoked */ }
        provider = null
    }
}
