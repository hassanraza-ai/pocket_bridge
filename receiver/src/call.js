// Only the named PocketBridge inputs. No media leaves this page.
const measure = async seconds => {
  const devices = await navigator.mediaDevices.enumerateDevices();
  function pick(kind) {
    const matches = devices.filter(d => d.kind === kind && /^PocketBridge(?:$|[ :(])/.test(d.label) &&
      d.deviceId !== "default" && d.deviceId !== "communications");
    if (matches.length !== 1)
      throw Error("Expected one PocketBridge " + kind + ". Start sharing both devices and check permissions.");
    return {deviceId: {exact: matches[0].deviceId}};
  }
  const stream = await navigator.mediaDevices.getUserMedia({
    video: {...pick("videoinput"), width: {ideal: 1280}, height: {ideal: 720}, frameRate: {ideal: 30}},
    audio: {...pick("audioinput"), echoCancellation: false, noiseSuppression: false, autoGainControl: false}
  });
  const track = stream.getVideoTracks()[0];
  const {width, height, frameRate} = track.getSettings();
  const reader = new MediaStreamTrackProcessor({track}).readable.getReader();
  const audio = new AudioContext();
  let timer;
  try {
    await audio.resume();
    const analyser = audio.createAnalyser();
    const source = audio.createMediaStreamSource(stream);
    source.connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    const canvas = new OffscreenCanvas(160, 90);
    const ctx = canvas.getContext("2d", {willReadFrequently: true});
    let peak = 0, probes = 0, signal = 0, frames = 0, changed = 0, lastPixels, first, previous;
    const gaps = [];
    await new Promise(resolve => setTimeout(resolve, 1500));
    timer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      let rms = 0;
      for (const s of samples) rms += s*s;
      rms = Math.sqrt(rms / samples.length);
      if (rms > 0.00316) signal++;
      peak = Math.max(peak, rms);
      probes++;
    }, 100);
    // Drain the last warm-up frame. Count incoming frames separately from
    // visible changes so a repeating driver cannot hide behind its advertised rate.
    const warm = await reader.read();
    if (warm.done) throw Error("Camera stopped before measurement");
    warm.value.close();
    do {
      const {done, value} = await reader.read();
      if (done) throw Error("Camera disconnected");
      const now = performance.now();
      try { ctx.drawImage(value, 0, 0, 160, 90); }
      finally { value.close(); }
      const pixels = ctx.getImageData(0, 0, 160, 90).data;
      if (frames) {
        gaps.push(now - previous);
        if (pixels.some((v, i) => v !== lastPixels[i])) changed++;
      } else first = now;
      lastPixels = pixels;
      frames++;
      previous = now;
    } while (previous - first < seconds * 1000);
    const duration = (previous - first) / 1000;
    gaps.sort((a,b) => a-b);
    const round = x => Math.round(x * 100) / 100;
    return {width, height, advertisedFps: frameRate, seconds: round(duration),
      browserFps: round((frames - 1) / duration), changedPreviewFps: round(changed / duration),
      p95FrameGapMs: round(gaps[Math.floor(gaps.length * .95)]),
      maxFrameGapMs: round(gaps.at(-1)), audioProbes: probes, aboveMinus50dB: signal,
      loudestRmsDbfs: peak ? round(20 * Math.log10(peak)) : null};
  } finally {
    clearInterval(timer);
    stream.getTracks().forEach(t => t.stop());
    await reader.cancel();
    await audio.close();
  }
};
async function run() {
  let status;
  try { status = await measure(5); }
  catch (_) { status = {error: true}; }
  await fetch(location.pathname + '/result', {method: 'POST', body: JSON.stringify(status)});
}
run();
