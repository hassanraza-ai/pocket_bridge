package ai.hassanraza.pocketbridge

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class TrustedPcTest {
    @Test fun migratesReplacesAndForgetsWithoutPlaintextFallback() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val name = "test_only_trust"
        val prefs = context.getSharedPreferences(name, 0)
        val peer = TrustedPc(context, name)
        peer.forget()
        try {
            val legacy = "a".repeat(64)
            val replacement = "b".repeat(64)
            check(prefs.edit().putString("key", legacy).commit())
            check(peer.read() == legacy)
            check(!prefs.contains("key") && prefs.contains("sealed_v1"))
            check(peer.remember(replacement))
            check(TrustedPc(context, name).read() == replacement)
            val ciphertext = checkNotNull(prefs.getString("sealed_v1", null))
            check(peer.forget() && !peer.saved)
            check(prefs.edit().putString("sealed_v1", ciphertext).commit())
            check(peer.read() == null && !peer.saved)
            check(peer.remember(legacy))
            check(prefs.edit().putString("sealed_v1", "invalid").commit())
            check(peer.read() == null && !peer.saved)
        } finally {
            peer.forget()
        }
    }
}
