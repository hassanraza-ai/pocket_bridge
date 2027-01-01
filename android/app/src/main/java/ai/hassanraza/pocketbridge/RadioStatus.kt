package ai.hassanraza.pocketbridge

import android.annotation.TargetApi
import android.content.Context
import android.net.TetheringInterface
import android.net.TetheringManager

// Isolate API 36 classes so older devices can continue sharing other features.
@TargetApi(36)
internal object RadioStatus {
    fun watch(context: Context, emit: (String) -> Unit): () -> Unit {
        val manager = requireNotNull(context.getSystemService(TetheringManager::class.java))
        val listener = object : TetheringManager.TetheringEventCallback {
            override fun onTetheredInterfacesChanged(interfaces: MutableSet<TetheringInterface>) {
                emit(if (interfaces.any { it.type == TetheringManager.TETHERING_WIFI }) "on" else "off")
            }
        }
        manager.registerTetheringEventCallback(context.mainExecutor, listener)
        return { manager.unregisterTetheringEventCallback(listener) }
    }
}
