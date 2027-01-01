package ai.hassanraza.pocketbridge

import kotlin.math.round

object Telemetry {
    fun sensor(kind: String, value: Any?, ms: Long = android.os.SystemClock.elapsedRealtime()): ByteArray {
        val sample = org.json.JSONArray().put(kind).put(ms).put(value ?: org.json.JSONObject.NULL)
        return byteArrayOf(10) + sample.toString().toByteArray()
    }

    fun location(lat: Double, lon: Double, accuracy: Double, precise: Boolean): ByteArray {
        require(lat in -90.0..90.0 && lon in -180.0..180.0 && accuracy in 0.0..40075000.0)
        // Reduce resolution even if Android granted full precision in an earlier session.
        val x = if (precise) lat else round(lat * 100) / 100
        val y = if (precise) lon else round(lon * 100) / 100
        val radius = if (precise) accuracy else maxOf(1000.0, accuracy)
        return byteArrayOf(5) + "[$x,$y,$radius]".toByteArray()
    }

    fun battery(level: Int, charging: Boolean): ByteArray {
        require(level in 0..100)
        return byteArrayOf(6, level.toByte(), if (charging) 1 else 0)
    }
}
