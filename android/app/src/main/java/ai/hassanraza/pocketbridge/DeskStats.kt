package ai.hassanraza.pocketbridge

internal object DeskStats {
    fun power(level: Int, charging: Boolean) = when {
        level !in 0..100 -> "Battery unavailable"
        charging -> "$level% · Charging"
        level <= 15 -> "$level% · Low battery"
        else -> "$level% · On battery"
    }

    fun output(rate: Int, camera: Boolean): String = when (rate) {
        -4 -> "Off"
        -3 -> "Measuring…"
        -2 -> "Output failed"
        -1 -> "Output unavailable"
        0 -> "No writes"
        in 1..999 -> if (camera) "$rate fps" else "$rate blocks/s"
        else -> "Unknown"
    }

    fun readings(camera: Int, mic: Int, ageMs: Long): String {
        if (ageMs > 5000) return "Linux readings delayed · Check connection"
        return "Camera · ${output(camera, true)}\nMicrophone · ${output(mic, false)}"
    }
}
