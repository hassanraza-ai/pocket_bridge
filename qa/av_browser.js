async () => {
  const wait = ms => new Promise(ok => setTimeout(ok, ms));
  const devices = await navigator.mediaDevices.enumerateDevices();
  console.log(JSON.stringify(devices.map(d => [d.kind, d.label])));
  const pick = kind => {
    const match = devices.find(d => d.kind === kind && d.label.includes("PocketBridge"));
    if (!match) throw Error("No PocketBridge " + kind);
    return {deviceId: {exact: match.deviceId}};
  };
  const stream = await navigator.mediaDevices.getUserMedia({
    video: {...pick("videoinput"), width: {exact: 1280}, height: {exact: 720}, frameRate: {ideal: 30}},
    audio: {...pick("audioinput"), echoCancellation: false, noiseSuppression: false, autoGainControl: false}
  });
  const video = stream.getVideoTracks()[0];
  const {width, height, frameRate} = video.getSettings();
  const reader = new MediaStreamTrackProcessor({track: video}).readable.getReader();
  const canvas = new OffscreenCanvas(192, 16);
  const ctx = canvas.getContext("2d", {willReadFrequently: true});
  const audio = new AudioContext({sampleRate: 48000});
  await audio.resume();
  const detector = audio.createAnalyser();
  detector.fftSize = 4096;
  detector.smoothingTimeConstant = 0;
  const source = audio.createMediaStreamSource(stream);
  source.connect(detector);
  const bins = new Float32Array(detector.frequencyBinCount);
  let audible = 0, probes = 0, transitions = 0, lastTone = 0, last = -1, fresh = 0, reads = 0;
  const gaps = [];
  try {
    await wait(2000);
    await window.markSteady();
    const timer = setInterval(() => {
      detector.getFloatFrequencyData(bins);
      const peak = Math.max(...bins);
      const hz = bins.indexOf(peak) * audio.sampleRate / detector.fftSize;
      const tone = [500, 1000].find(f => Math.abs(f - hz) < 15);
      if (peak > -48 && tone) {
        audible++;
        if (lastTone && tone !== lastTone) transitions++;
        lastTone = tone;
      }
      probes++;
    }, 100);
    const start = performance.now();
    let previous = start;
    while (performance.now() - start < 20000) {
      const {value: frame, done} = await reader.read();
      if (done) throw Error("Camera stopped early");
      // Read the six-bit frame number, not the nominal device rate.
      try { ctx.drawImage(frame, 0, 0, 192, 16, 0, 0, 192, 16); }
      finally { frame.close(); }
      const pixels = ctx.getImageData(0, 8, 192, 1).data;
      let id = 0;
      for (let i = 0; i < 6; i++) id |= (pixels[4 * (16 + 32 * i)] > 128 ? 1 : 0) << i;
      reads++;
      if (id === last) continue;
      const now = performance.now();
      if (fresh) gaps.push(now - previous);
      previous = now;
      last = id;
      fresh++;
    }
    clearInterval(timer);
    const seconds = (performance.now() - start) / 1000;
    gaps.sort((a,b) => a-b);
    return {width, height, frameRate, seconds, reads, fresh, fps: (fresh - 1) / seconds,
            p95GapMs: gaps[Math.floor(gaps.length * .95)], maxGapMs: Math.max(...gaps), audible, probes, transitions};
  } finally {
    stream.getTracks().forEach(t => t.stop());
    await reader.cancel();
    await audio.close();
  }
}
