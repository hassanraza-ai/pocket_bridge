"""Stage Flutter's platform runners outside the source tree."""
from pathlib import Path
import re
import shutil
import sys

studio = Path(__file__).resolve().parent
native = studio.parent / "android/app"
out = Path(sys.argv[1]).resolve()
if not (out / ".metadata").is_file() or studio.parent in out.parents or studio.parent == out:
    raise SystemExit("Use the temporary Flutter runner directory.")
for name in ("lib", "test"):
    shutil.rmtree(out / name, ignore_errors=True)
    shutil.copytree(studio / name, out / name)
shutil.copy(studio / "pubspec.yaml", out)
(out / "analysis_options.yaml").unlink(missing_ok=True)

cmake = out / "linux/CMakeLists.txt"
cmake.write_text(cmake.read_text().replace("ai.hassanraza.pocketbridge", "ai.hassanraza.pocketbridge.studio"))
runner = out / "linux/runner/my_application.cc"
runner.write_text(runner.read_text().replace('"pocketbridge"', '"PocketBridge Studio"')
    .replace("gtk_window_set_default_size(window,", """g_signal_connect(window, "delete-event", G_CALLBACK(+[](GtkWidget* widget, GdkEvent*, gpointer) -> gboolean {
    gtk_window_iconify(GTK_WINDOW(widget));
    return TRUE;
  }), nullptr);
  gtk_window_set_default_size(window,"""))

app = out / "android/app"
src = app / "src/main"
shutil.rmtree(src)
shutil.copytree(native / "src/main", src)
shutil.copy(studio / "android/StudioPicker.kt", src / "java/ai/hassanraza/pocketbridge")
manifest = src / "AndroidManifest.xml"
activity = """<meta-data android:name="flutterEmbedding" android:value="2"/>
        <activity android:name=".StudioPicker" android:exported="false"
            android:configChanges="orientation|keyboardHidden|keyboard|screenSize|smallestScreenSize|locale|layoutDirection|fontScale|screenLayout|density|uiMode"
            android:hardwareAccelerated="true" android:windowSoftInputMode="adjustResize"/>
        """
manifest.write_text(manifest.read_text().replace('<activity android:name=".MainActivity"', activity + '<activity android:name=".MainActivity"'))
strings = src / "res/values/strings.xml"
strings.write_text(strings.read_text().replace(">PocketBridge<", ">PocketBridge Studio<"))
gradle = re.sub(r' version "[^"]+"', '', (native / "build.gradle.kts").read_text())
gradle = gradle.replace('id("org.jetbrains.kotlin.android")', 'id("org.jetbrains.kotlin.android")\n    id("dev.flutter.flutter-gradle-plugin")')
# Use an ephemeral test key with optimized Dart and a distinct application ID.
gradle = gradle.replace('applicationId = "ai.hassanraza.pocketbridge"', 'applicationId = "ai.hassanraza.pocketbridge.studio"')
gradle = re.sub(r'versionCode = \d+', 'versionCode = 7', gradle)
gradle = re.sub(r'versionName = "[^"]+"', 'versionName = "0.7.0-alpha"', gradle)
gradle = gradle.replace('buildTypes {', '''buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("debug")
            isMinifyEnabled = false
            isShrinkResources = false
            versionNameSuffix = "-studio"
        }''')
(app / "build.gradle.kts").write_text(gradle + '\nflutter { source = "../.." }\n')

# Only the isolated Studio build embeds the session surface.
package = src / "java/ai/hassanraza/pocketbridge"
shutil.copy(studio / "android/SessionHost.kt", package)
main = package / "MainActivity.kt"
source = main.read_text()
anchor = "    }\n\n    private fun normalizedCode()"
assert source.count(anchor) == 1
source = source.replace(anchor, """
        val pairingActions = (0 until pairing.childCount).map { pairing.getChildAt(it) }
            .filterIsInstance<Button>().filterNot { it is Switch }
        val pickerButton = settings.getChildAt(settings.indexOfChild(presets) - 1) as? Button
        if (pickerButton != null && pairingActions.size >= 2) {
            studioSession = SessionHost(this, root, status, summary,
                sensorsPanel, playbackPanel, volume, bluetoothOutput, sound, preview, { connection }, {
                    val choice = currentChoice
                    when {
                        choice == null -> "Session"
                        choice.exchange -> "Files & text"
                        choice.radios -> "Bluetooth & hotspot"
                        choice.display -> "Extended display"
                        choice.speaker -> "Phone speaker"
                        choice.document -> "Document camera"
                        choice.controller == "slides" -> "Slide remote"
                        choice.controller == "media" -> "Media remote"
                        choice.controller == "game" -> "Gamepad"
                        choice.controller == "tablet" -> "Drawing tablet"
                        choice.touch && choice.keyboard -> "Mouse & keyboard"
                        choice.touch -> "Touchpad"
                        choice.keyboard -> "Keyboard"
                        choice.video && choice.mic -> "Video call"
                        choice.video -> "Camera"
                        choice.mic -> "Microphone"
                        else -> "Sensors"
                    }
                }, mapOf(
                "scan" to pairingActions[0], "manual" to pairingActions[1], "pick" to pickerButton,
                "start" to startButton, "stop" to stopButton, "disconnect" to disconnectButton,
                "remember" to remember, "biometric" to confirmSave, "forget" to forget,
                "background" to backgroundChoice, "front" to front, "hd" to hd, "document" to document,
                "precise" to precise, "file" to chooseFile
            )) {
                when {
                    sharing -> "live"
                    standby -> "standby"
                    connection != null || pending != null -> "busy"
                    peer != null -> "pair"
                    else -> "waiting"
                }
            }.also { it.mount() }
        }
""" + anchor)
# Manual pairing uses the existing protected input field.
source = source.replace('                    promptCode()', '''                    run {
                        if (studioSession?.requestCode(code) != true) promptCode()
                    }''').replace('class MainActivity : ComponentActivity() {',
                    'class MainActivity : ComponentActivity() {\n    private var studioSession: SessionHost? = null')
assert source.count("studioSession?.requestCode") == 1 and source.count("private var studioSession:") == 1
assert source.count("controller.begin(selection.controller)") == 1
source = source.replace("controller.begin(selection.controller)", "if (studioSession == null) controller.begin(selection.controller)")
main.write_text(source)

shutil.copy(studio / "android/Wire.kt", package)
link = package / "Link.kt"
source = link.read_text()
for before, after in [
    ('@Volatile private var idle = false', 'private val wire = Wire(code.startsWith("auto:"))\n    private val idle get() = wire.idle'),
    ('onIdle != null || socket?.send("start")', 'onIdle != null || !wire.resume() || socket?.send("start")'),
    ('        idle = false\n', ''),
    ('        idle = true', '        if (!wire.pause()) return fail("Session ended")'),
    ('                    paired = true', '                    if (!wire.ready()) { fail("Session ended"); return@post }\n                    paired = true'),
    ('                    handler.removeCallbacks(idleTimeout)', '                    if (!wire.acknowledged()) { fail("Stop timed out"); return@post }\n                    handler.removeCallbacks(idleTimeout)'),
    ('if (!ended.compareAndSet(false, true)) return', 'if (!ended.compareAndSet(false, true)) return\n        wire.close()'),
]:
    assert source.count(before) == 1, before
    source = source.replace(before, after)
source = source.replace('    private fun enableInput()', '''    internal fun studioMode(): String? = when {
        !paired || ended.get() || inputEnded || idle -> null
        granted -> "touch"
        approved -> mode
        else -> null
    }

    private fun enableInput()''')
link.write_text(source)
