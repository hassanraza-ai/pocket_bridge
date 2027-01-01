package ai.hassanraza.pocketbridge

import android.widget.EditText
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

    @Test fun connectOverReverseTunnel() {
        val args = InstrumentationRegistry.getArguments()
        val url = requireNotNull(args.getString("pair"))
        val code = requireNotNull(args.getString("code"))
        ActivityScenario.launch(MainActivity::class.java).use {
            onView(withText("Start sharing")).perform(click())
            awaitStatus("Scan the computer QR first")
            onView(withText("Enter QR address manually")).perform(scrollTo(), click())
            onView(isAssignableFrom(EditText::class.java)).perform(replaceText(url), closeSoftKeyboard())
            onView(withText("Use address")).perform(click())
            awaitStatus("Direct USB")
            onView(withText("Battery and charging")).perform(scrollTo(), click())
            onView(withText("Camera")).perform(scrollTo(), click())
            val bad = (if (code.startsWith('0')) "1" else "0") + code.drop(1)
            onView(withContentDescription("Pairing code")).perform(scrollTo(), replaceText(bad), closeSoftKeyboard())
            onView(withText("Start sharing")).perform(click())
            awaitStatus("Check the current code")
            onView(withContentDescription("Pairing code")).perform(scrollTo(), replaceText(code), closeSoftKeyboard())
            onView(withText("Start sharing")).perform(click())
            awaitStatus("Sharing over USB")
            Thread.sleep(7000)
            onView(withText("Stop sharing")).perform(click())
            awaitStatus("Stopped")
        }
    }
}
