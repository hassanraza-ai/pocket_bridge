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
runner.write_text(runner.read_text().replace('"pocketbridge"', '"PocketBridge Studio"'))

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
gradle = gradle.replace('buildTypes {', '''buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("debug")
            isMinifyEnabled = false
            isShrinkResources = false
            versionNameSuffix = "-studio"
        }''')
(app / "build.gradle.kts").write_text(gradle + '\nflutter { source = "../.." }\n')
