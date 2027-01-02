package ai.hassanraza.pocketbridge

import android.app.Activity
import android.app.Instrumentation
import android.content.Intent
import android.graphics.BitmapFactory
import android.util.Base64
import android.widget.EditText
import androidx.test.espresso.intent.Intents
import androidx.test.espresso.intent.matcher.IntentMatchers.hasComponent
import com.google.zxing.BinaryBitmap
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import androidx.test.core.app.ActivityScenario
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.*
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.*
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class CableTest {
    private fun awaitStatus(prefix: String) {
        repeat(100) {
            try {
                onView(withSubstring(prefix)).check(matches(isDisplayed()))
                return
            } catch (_: androidx.test.espresso.NoMatchingViewException) {
                Thread.sleep(100)
            }
        }
        error("Missing status: $prefix")
    }

    // The emulator is behind NAT, whereas a physical phone owns the gateway IP.
    // Copy the actual gateway datagram into that guest, without passing the PC
    // address, TLS pin, credentials or code to the test on the second invocation.
    private fun deliverFromVirtualGateway() {
        val prefs = InstrumentationRegistry.getInstrumentation().targetContext
            .getSharedPreferences("usb_tether", 0)
        check(!prefs.contains("key") && prefs.contains("sealed_v1"))
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val key = checkNotNull(TrustedPc(context).read()) { "Enrollment did not persist" }
        DatagramSocket().use { socket ->
            socket.soTimeout = 8000
            val request = "virtual-gateway".toByteArray()
            socket.send(DatagramPacket(request, request.size, InetAddress.getByName("192.168.42.1"), 38441))
            val packet = DatagramPacket(ByteArray(384), 384)
            socket.receive(packet)
            val message = String(packet.data, 0, packet.length, Charsets.US_ASCII)
            check(Tether(key).verify(message) != null) { "Gateway message failed verification" }
            check(Tether(key).verify(message.replace("42.11", "42.12")) == null) { "Modified address accepted" }
            val local = InetAddress.getByName("127.0.0.1")
            repeat(3) {
                socket.send(DatagramPacket(packet.data, packet.length, local, 38441))
                Thread.sleep(350)
            }
        }
    }

    private fun scanDashboard(encoded: String, url: String?) {
        val png = Base64.decode(encoded, Base64.DEFAULT)
        val bitmap = BitmapFactory.decodeByteArray(png, 0, png.size)
        val w = bitmap.width
        val h = bitmap.height
        val rgb = IntArray(w * h)
        bitmap.getPixels(rgb, 0, w, 0, 0, w, h)
        val result = QRCodeReader().decode(BinaryBitmap(HybridBinarizer(RGBLuminanceSource(w, h, rgb))))
        check(if (url == null) result.text.startsWith("PBSCAN1\n") else result.text == url) { "Dashboard QR differs from receiver address" }
        // Replace only optical capture. Exercise the actual button and ScanContract callback.
        Intents.init()
        try {
            val response = Intent().putExtra("SCAN_RESULT", result.text)
                .putExtra("SCAN_RESULT_FORMAT", "QR_CODE")
            Intents.intending(hasComponent("com.journeyapps.barcodescanner.CaptureActivity"))
                .respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, response))
            onView(withText("Scan computer QR")).perform(scrollTo(), click())
            awaitStatus("USB tether")
        } finally {
            Intents.release()
        }
    }

    @Test fun connectAndStream() {
        val args = InstrumentationRegistry.getArguments()
        if (args.getString("callback") == "yes") {
            check(android.os.Build.VERSION.SDK_INT >= 36)
            val instrumentation = InstrumentationRegistry.getInstrumentation()
            val reports = java.util.concurrent.LinkedBlockingQueue<String>()
            repeat(2) {
                var close: (() -> Unit)? = null
                instrumentation.runOnMainSync {
                    close = RadioStatus.watch(instrumentation.targetContext) { reports.offer(it) }
                }
                try {
                    check(reports.poll(15, java.util.concurrent.TimeUnit.SECONDS) in setOf("off", "on"))
                } finally {
                    instrumentation.runOnMainSync { requireNotNull(close).invoke() }
                    reports.clear()
                }
            }
            return
        }
        val transfer = args.getString("parcel")
        if (transfer != null) {
            val context = InstrumentationRegistry.getInstrumentation().targetContext
            val resolver = context.contentResolver
            val bytes = ByteArray(131089) { (it % 251).toByte() }
            val file = requireNotNull(resolver.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,
                android.content.ContentValues().apply {
                    put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, "pb-fixture.bin")
                    put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "application/octet-stream")
                }))
            try {
                fun picker(action: String, label: String) {
                    Intents.init()
                    try {
                        val response = Intent().setData(file)
                        Intents.intending(androidx.test.espresso.intent.matcher.IntentMatchers.hasAction(action))
                            .respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, response))
                        onView(withText(label)).perform(scrollTo(), click())
                    } finally { Intents.release() }
                }
                ActivityScenario.launch(MainActivity::class.java).use {
                    scanDashboard(requireNotNull(args.getString("qr")), null)
                    awaitStatus("PC reachable")
                    onView(withText("Files and text")).perform(scrollTo(), click())
                    if (transfer == "upload") {
                        requireNotNull(resolver.openOutputStream(file)).use { it.write(bytes) }
                        picker(Intent.ACTION_OPEN_DOCUMENT, "Choose file for PC")
                        awaitStatus("131089 bytes. Start sharing")
                    }
                    onView(withText("Start sharing")).perform(click())
                    if (transfer == "upload") {
                        awaitStatus("Select one item")
                        onView(withText("Offer file to PC")).perform(scrollTo(), click())
                        awaitStatus("PC verified the transfer")
                    } else {
                        awaitStatus("Accept from your PC?")
                        onView(withText("Accept for review")).perform(scrollTo(), click())
                        awaitStatus("Transfer verified")
                        if (transfer == "download") {
                            picker(Intent.ACTION_CREATE_DOCUMENT, "Stop and save file…")
                            awaitStatus("File saved")
                            val saved = requireNotNull(resolver.openInputStream(file)).use { it.readBytes() }
                            check(bytes.contentEquals(saved))
                            return
                        }
                        onView(withText("Selected text only")).check(matches(isDisplayed()))
                    }
                    Thread.sleep(450)
                    onView(withText("Stop sharing")).perform(click())
                    awaitStatus("Stopped")
                }
            } finally {
                resolver.delete(file, null, null)
            }
            return
        }
        if (args.getString("display") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use {
                scanDashboard(requireNotNull(args.getString("qr")), null)
                awaitStatus("PC reachable")
                onView(withText("Call")).perform(scrollTo(), click())
                onView(withText("Extended display · Sway")).perform(scrollTo(), click())
                onView(withText("Camera")).check(matches(isNotChecked()))
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Rotate view")
                var blue = false
                for (attempt in 1..60) {
                    onView(withContentDescription("Linux second monitor")).check { view, error ->
                        if (error != null) throw error
                        val image = view as android.widget.ImageView
                        val bmp = (image.drawable as android.graphics.drawable.BitmapDrawable).bitmap
                        check(bmp.width == 1280 && bmp.height == 720)
                        val color = bmp.getPixel(640, 360)
                        check(android.graphics.Color.red(color) < 170 || android.graphics.Color.blue(color) > 70)
                        blue = android.graphics.Color.blue(color) > 170 && android.graphics.Color.red(color) < 70
                    }
                    if (blue) break
                    Thread.sleep(150)
                }
                check(blue) { "The second window never reached the display" }
                onView(withText("Rotate view")).perform(click())
                Thread.sleep(900)
                onView(withText("Stop display")).perform(click())
                awaitStatus("Stopped")
            }
            return
        }
        if (args.getString("document") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use {
                scanDashboard(requireNotNull(args.getString("qr")), null)
                awaitStatus("PC reachable")
                onView(withText("Call")).perform(scrollTo(), click())
                onView(withText("Document camera")).perform(scrollTo(), click())
                onView(withText("Use front camera")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Camera 720p")
                onView(withText("Show desk view")).perform(scrollTo(), click())
                onView(withContentDescription("Linux call health")).perform(scrollTo())
                awaitStatus("Output unavailable")
                onView(withText("Hide desk view")).perform(scrollTo(), click())
                Thread.sleep(5500)
                onView(withText("Rotate")).perform(scrollTo(), click())
                onView(withText("Crop · 1×")).perform(scrollTo(), click())
                Thread.sleep(1200)
                onView(withText("Freeze page")).perform(scrollTo(), click())
                Thread.sleep(3000)
                onView(withText("Resume live page")).perform(scrollTo(), click())
                Thread.sleep(1600)
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Stopped")
            }
            return
        }
        if (args.getString("radios") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use {
                scanDashboard(requireNotNull(args.getString("qr")), null)
                awaitStatus("PC reachable")
                onView(withText("Call")).perform(scrollTo(), click())
                onView(withText("Phone radios · Bluetooth and hotspot")).perform(scrollTo(), click())
                onView(withText("Camera")).check(matches(isNotChecked()))
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                val context = InstrumentationRegistry.getInstrumentation().targetContext
                if (context.packageManager.hasSystemFeature(android.content.pm.PackageManager.FEATURE_BLUETOOTH_LE)) {
                    awaitStatus("Scan for 10 seconds?")
                    onView(withText("Decline")).perform(click())
                }
                awaitStatus("Wi-Fi hotspot unknown")
                Thread.sleep(650)
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Stopped")
            }
            return
        }
        if (args.getString("slides") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use {
                scanDashboard(requireNotNull(args.getString("qr")), null)
                awaitStatus("PC reachable")
                onView(withText("Mouse & keyboard")).perform(scrollTo(), click())
                onView(withText("Slide remote")).perform(scrollTo(), click())
                onView(withText("Keyboard")).check(matches(isNotChecked()))
                onView(withText("Touchpad")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Slide remote ready")
                for (label in listOf("Next slide", "Previous slide", "Blank screen", "Exit show")) {
                    onView(withText(label)).perform(scrollTo(), click())
                    awaitStatus("$label · Key sent")
                    Thread.sleep(280)
                }
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Stopped")
            }
            return
        }
        if (args.getString("remote") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use { app ->
                scanDashboard(requireNotNull(args.getString("qr")), null)
                awaitStatus("PC reachable")
                onView(withText("Call")).perform(scrollTo(), click())
                onView(withText("Microphone only")).perform(scrollTo(), click())
                onView(withText("Camera")).check(matches(isNotChecked()))
                onView(withText("Microphone")).check(matches(isChecked()))
                onView(withText("Camera only")).perform(scrollTo(), click())
                onView(withText("Camera")).check(matches(isChecked()))
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Mouse & keyboard")).perform(scrollTo(), click())
                onView(withText("Camera")).check(matches(isNotChecked()))
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Touchpad")).check(matches(isChecked()))
                onView(withText("Keyboard")).check(matches(isChecked()))
                onView(withText("Mic + controls")).perform(scrollTo(), click())
                onView(withText("Microphone")).check(matches(isChecked()))
                onView(withText("Camera")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Mouse and keyboard enabled")
                onView(withContentDescription("PC touchpad")).perform(scrollTo(), click())
                onView(withContentDescription("Text for PC")).perform(scrollTo(), replaceText("Bridge 7!"), closeSoftKeyboard())
                onView(withText("Send")).perform(scrollTo(), click())
                awaitStatus("Text sent to PC")
                onView(withText("Enter")).perform(scrollTo(), click())
                awaitStatus("Key sent to PC")
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Still connected")
                onView(withText("Touchpad")).check(matches(isNotChecked()))
                onView(withText("Keyboard")).check(matches(isNotChecked()))
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Microphone only")).perform(scrollTo(), click())
                onView(withText("Keep sharing in background")).perform(scrollTo(), click()).check(matches(isChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Sharing with")
                app.moveToState(androidx.lifecycle.Lifecycle.State.CREATED)
                Thread.sleep(2400)
                val nm = InstrumentationRegistry.getInstrumentation().targetContext
                    .getSystemService(android.app.NotificationManager::class.java)
                check(requireNotNull(nm).activeNotifications.any { it.id == 1843 })
                app.moveToState(androidx.lifecycle.Lifecycle.State.RESUMED)
                app.recreate()
                awaitStatus("Sharing with")
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Still connected")
                onView(withText("Keep sharing in background")).perform(scrollTo(), click()).check(matches(isNotChecked()))
                onView(withText("Gamepad")).perform(scrollTo(), click())
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Gamepad · Approve")
                Thread.sleep(800)
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Still connected")
                onView(withText("Disconnect")).perform(click())
                awaitStatus("Disconnected")
            }
            return
        }
        if (args.getString("speaker") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use { app ->
                onView(withText("Enter QR address manually")).perform(scrollTo(), click())
                onView(isAssignableFrom(EditText::class.java))
                    .perform(replaceText(requireNotNull(args.getString("pair"))), closeSoftKeyboard())
                onView(withText("Use address")).perform(click())
                awaitStatus("PC reachable")
                onView(withContentDescription("Pairing code")).perform(scrollTo(),
                    replaceText(requireNotNull(args.getString("code"))), closeSoftKeyboard())
                onView(withText("Microphone")).perform(scrollTo(), click())
                onView(withText("Use phone as speaker")).perform(scrollTo(), click())
                onView(withText("Microphone")).check(matches(isNotChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Route PC audio")
                app.onActivity { check(it.phoneAudio?.playing == false && it.phoneAudio?.signalBlocks == 0) }
                onView(withText("Use connected Bluetooth audio")).perform(scrollTo(), click())
                onView(withText("Enable sound")).perform(scrollTo(), click())
                awaitStatus("Connect one Bluetooth audio")
                app.onActivity { check(it.phoneAudio?.playing == false && it.phoneAudio?.signalBlocks == 0) }
                onView(withText("Use connected Bluetooth audio")).perform(scrollTo(), click())
                onView(withText("Enable sound")).perform(scrollTo(), click())
                Thread.sleep(2500)
                app.onActivity { check((it.phoneAudio?.signalBlocks ?: 0) >= 20) }
                onView(withText("Mute")).perform(scrollTo(), click())
                app.onActivity { check(it.phoneAudio?.playing == false) }
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Stopped")
                app.onActivity { check(it.phoneAudio == null) }
            }
            return
        }
        if (args.getString("resume") == "yes") {
            ActivityScenario.launch(MainActivity::class.java).use {
                awaitStatus("Waiting for your trusted PC")
                deliverFromVirtualGateway()
                awaitStatus("Tether connected")
                Thread.sleep(2000)
                onView(withText("Battery and charging")).perform(scrollTo(), click())
                onView(withText("Camera")).perform(scrollTo(), click())
                onView(withText("HD · 720p at 30 fps")).check(matches(isChecked()))
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Sharing with")
                Thread.sleep(7000)
                onView(withText("Stop sharing")).perform(click())
                awaitStatus("Stopped")
            }
            return
        }
        val url = requireNotNull(args.getString("pair"))
        val tether = url.contains("#pbt1=")
        val usb = url.contains("#usb1=")
        val code = requireNotNull(args.getString("code"))
        ActivityScenario.launch(MainActivity::class.java).use {
            onView(withText("Start sharing")).perform(click())
            awaitStatus("Scan the computer QR first")
            if (tether) {
                // Preserve device choices across a scan. No permission
                // or capture should happen while the pairing code is missing.
                onView(withText("Microphone")).perform(scrollTo(), click())
                onView(withText("Touchpad")).perform(scrollTo(), click())
                scanDashboard(requireNotNull(args.getString("qr")), url)
                awaitStatus("PC reachable")
                onView(withText("Start sharing")).perform(click())
                onView(withText("Enter the pairing code")).check(matches(isDisplayed()))
                onView(withText("Enter code")).perform(click())
                onView(withContentDescription("Pairing code")).check(matches(hasFocus())).perform(closeSoftKeyboard())
                for (label in listOf("Microphone", "Touchpad")) {
                    onView(withText(label)).check(matches(isChecked())).perform(scrollTo(), click())
                }
                onView(withContentDescription("Pairing code")).perform(scrollTo(), replaceText(code), closeSoftKeyboard())
                onView(withText("Start sharing")).perform(click())
                onView(withText("Choose what to share")).check(matches(isDisplayed()))
                onView(withText("Battery only for a connection test")).perform(click())
                awaitStatus("Battery and charging selected")
                onView(withText("Reconnect to this PC automatically")).perform(scrollTo(), click())
            } else {
                onView(withText("Enter QR address manually")).perform(scrollTo(), click())
                onView(isAssignableFrom(EditText::class.java)).perform(replaceText(url), closeSoftKeyboard())
                onView(withText("Use address")).perform(click())
                awaitStatus(if (usb) "Direct USB" else "Local network")
                awaitStatus("PC reachable")
            }
            onView(withText("Camera")).perform(scrollTo(), click())
            onView(withText("HD · 720p at 30 fps")).check(matches(isChecked()))
            if (tether) onView(withText("Microphone")).perform(scrollTo(), click())
            val bad = (if (code.startsWith('0')) "1" else "0") + code.drop(1)
            onView(withContentDescription("Pairing code")).perform(scrollTo(), replaceText(bad), closeSoftKeyboard())
            if (tether) {
                // No enrolled biometric on this clean emulator. Never configure a lock or enrollment.
                onView(withText("Confirm this save with biometrics")).perform(scrollTo(), click())
                onView(withText("Start sharing")).perform(click())
                awaitStatus("Save not confirmed")
                onView(withText("Confirm this save with biometrics")).perform(scrollTo(), click())
            }
            onView(withText("Start sharing")).perform(click())
            awaitStatus("Check the current code")
            // A failed pairing resets sensitive toggles. Opt in again on the successful attempt.
            if (tether) onView(withText("Motion sensors")).perform(scrollTo(), click())
            onView(withText("Battery and charging")).perform(scrollTo(), click())
            onView(withContentDescription("Pairing code")).perform(scrollTo(), replaceText(code), closeSoftKeyboard())
            onView(withText("Start sharing")).perform(click())
            awaitStatus(if (usb) "Sharing over USB" else "Sharing with")
            if (tether) {
                Thread.sleep(4000)
                onView(withText("Stop motion")).perform(scrollTo(), click())
                onView(withText("motion stopped")).check(matches(isDisplayed()))
                Thread.sleep(3000)
            } else Thread.sleep(7000)
            onView(withText("Stop sharing")).perform(click())
            awaitStatus("Stopped")
        }
    }
}
