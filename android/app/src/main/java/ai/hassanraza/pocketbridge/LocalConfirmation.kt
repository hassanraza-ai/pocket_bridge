package ai.hassanraza.pocketbridge

import android.app.Activity
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.SystemClock

/** Single outstanding action, bound to the exact scanned peer object and a short deadline. */
internal class ApprovalWindow(private val clock: () -> Long) {
    private var active: Any? = null
    private var target: Any? = null
    private var expires = 0L

    fun begin(peer: Any): Any {
        target = peer
        expires = clock() + 30_000
        return Any().also { active = it }
    }

    fun finish(ticket: Any, peer: Any?, success: Boolean): Boolean {
        if (ticket !== active) return false
        val accepted = success && target === peer && clock() < expires
        cancel()
        return accepted
    }

    fun cancel() {
        target = null
        active = null
    }
}

/** A local opt-in check for this save operation. It never authenticates a PC login. */
internal class LocalConfirmation(private val activity: Activity) {
    private val handler = Handler(Looper.getMainLooper())
    private val window = ApprovalWindow(SystemClock::elapsedRealtime)
    private var signal: CancellationSignal? = null
    val busy get() = signal != null

    fun cancel() {
        val old = signal
        signal = null
        window.cancel()
        handler.removeCallbacksAndMessages(null)
        old?.cancel()
    }

    fun ask(target: Peer, current: () -> Peer?, result: (Boolean) -> Unit) {
        cancel()
        if (Build.VERSION.SDK_INT < 30) {
            result(false)
            return
        }
        val ticket = window.begin(target)
        val request = CancellationSignal()
        signal = request
        fun settle(success: Boolean) {
            if (signal !== request) return
            val allow = window.finish(ticket, current(), success)
            cancel()
            result(allow)
        }
        try {
            val strong = BiometricManager.Authenticators.BIOMETRIC_STRONG
            if (activity.getSystemService(BiometricManager::class.java)?.canAuthenticate(strong)
                != BiometricManager.BIOMETRIC_SUCCESS) {
                settle(false)
                return
            }
            val prompt = BiometricPrompt.Builder(activity)
                .setTitle("Remember this PocketBridge PC?")
                .setSubtitle("USB tether · " + target.address)
                .setDescription("Allow idle reconnection to this PC. Sharing still needs a separate action.")
                .setAllowedAuthenticators(strong)
                .setConfirmationRequired(true)
                .setNegativeButton("Cancel", activity.mainExecutor) { _, _ -> settle(false) }
                .build()
            handler.postDelayed({ settle(false) }, 30_000)
            prompt.authenticate(request, activity.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) = settle(true)
                override fun onAuthenticationError(code: Int, message: CharSequence) = settle(false)
            })
        } catch (_: RuntimeException) {
            settle(false)
        }
    }
}
