"""Additional real-device compatibility probe, only for the synthetic Linux VM."""
from pathlib import Path
import asyncio
import json

from playwright.async_api import async_playwright


async def verify(sources):
    # Do not open a generic device on a workstation. The test namespace has one
    # virtual camera and one isolated audio server with no hardware devices.
    if sorted(Path("/dev").glob("video[0-9]*")) != [Path("/dev/video42")]:
        raise RuntimeError("Expected a single synthetic camera")
    assert Path("/sys/class/video4linux/video42/name").read_text().strip() == "PocketBridge"
    names = [s.split()[1] for s in sources.splitlines() if s.strip() and ".monitor" not in s]
    if len(names) != 1 or not names[0].startswith("pocketbridge_"):
        raise RuntimeError("Expected the dedicated test source")
    async with async_playwright() as pw:
        firefox = await pw.firefox.launch(firefox_user_prefs={
            "media.navigator.permission.disabled": True,
            "media.navigator.streams.fake": False,
            "media.webrtc.camera.allow-pipewire": False,
            "media.autoplay.default": 0,
        })
        try:
            page = await firefox.new_page()
            await page.route("http://127.0.0.1:9876/", lambda route: route.fulfill(
                content_type="text/html", body="<button>Check test devices</button>"))
            await page.goto("http://127.0.0.1:9876/")
            await page.click("button")
            data = await asyncio.wait_for(page.evaluate("""
            async () => {
              const stream = await navigator.mediaDevices.getUserMedia({
                video: {width: {ideal: 1280}, height: {ideal: 720}},
                audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: false}
              });
              const video = document.createElement("video");
              video.muted = true;
              video.srcObject = stream;
              document.body.appendChild(video);
              const ac = new AudioContext();
              try {
                const tracks = stream.getTracks();
                if (tracks.length !== 2 || tracks.some(t => !t.label.includes("PocketBridge")))
                  throw Error("Unexpected Firefox track labels");
                await video.play();
                await ac.resume();
                const src = ac.createMediaStreamSource(stream);
                const analyser = ac.createAnalyser();
                src.connect(analyser);
                const samples = new Float32Array(analyser.fftSize);
                const canvas = document.createElement("canvas");
                canvas.width = 192;
                canvas.height = 32;
                const ctx = canvas.getContext("2d", {willReadFrequently:true});
                const ids = new Set();
                let audible = 0;
                for (let i = 0; i < 50; i++) {
                  await new Promise(resolve => setTimeout(resolve, 80));
                  ctx.drawImage(video, 0, 0);
                  const row = ctx.getImageData(0, 16, 192, 1).data;
                  let id = 0;
                  for(let j = 0; j < 6; j++)
                    if (row[4 * (16 + 32*j)] > 128) id |= 1 << j;
                  ids.add(id);
                  analyser.getFloatTimeDomainData(samples);
                  if (samples.some(s => Math.abs(s) > .01)) audible++;
                }
                return {width:video.videoWidth, height:video.videoHeight, ids:ids.size, audible};
              } finally {
                stream.getTracks().forEach(track => track.stop());
                await ac.close();
              }
            }
            """), 18)
            print("Firefox simultaneous inputs", firefox.version, json.dumps(data), flush=True)
            assert data["width"] == 1280 and data["height"] == 720
            assert data["ids"] >= 12 and data["audible"] >= 35
        finally:
            await firefox.close()
