# Performance and limits

## Receiver transport

Run `python stream_load.py --quality 75 --seconds 30`. The test pairs against a local receiver. It sends a pre-encoded, noisy 640 × 480 JPEG at 15 fps, mono 48 kHz PCM every 20 ms, and motion at 50 Hz. Sequence numbers in JPEG comments, PCM peaks and motion timestamps match each send with its arrival on the dashboard socket. The test fails on duplicates or when more than 5% of any stream misses the dashboard.

Linux cloud workspace, one 30-second trial per setting. All three runs delivered 450 video frames, 1,500 audio meter updates and 1,500 motion updates each. Latency columns show median and 95th percentile in milliseconds.

| JPEG quality | Payload Mb/s | CPU % | Video ms | Audio ms | Motion ms | A/V arrival gap p95 ms |
|---|---:|---:|---|---|---|---:|
| 48 | 12.630 | 14.93 | 3.85 / 7.90 | 1.41 / 6.29 | 1.50 / 6.46 | 1.20 |
| 75 | 17.474 | 16.61 | 4.44 / 9.71 | 1.47 / 7.57 | 1.53 / 7.93 | 1.30 |
| 88 | 22.936 | 18.33 | 5.17 / 9.89 | 1.66 / 7.43 | 1.77 / 7.72 | 1.38 |

CPU is process CPU time divided by elapsed time, including the test clients, with 100% equal to one logical core. Payload counts the three sender streams before framing. The arrival gap is the absolute difference between matched dashboard video and meter events. The receiver decodes the JPEG, but these measurements exclude TLS, phone encoding, browser rendering, scheduling by virtual devices, call apps and tethering. The test uses the same frame rate for all qualities. The browser's data saver also lowers its frame rate.

## Optional 720p stress test

Run `python stream_load.py --hd --quality 68 --seconds 30`. The Linux workspace received all 900 generated 1280 × 720 frames, 1,500 audio meter updates and 1,500 motion updates. Combined payload was 91.226 Mb/s and process CPU was 50.16%. Video p50/p95 was 12.52/30.25 ms, audio 9.85/27.63 ms and motion 10.06/29.11 ms. The matched arrival gap p95 was 1.71 ms. The sender schedules three frames per five 20 ms ticks. This exercises the receiver at an average 30 fps using an intentionally noisy input. A real phone still has to capture, resize, encode and transmit each frame, and the tether has to carry it.

## Codec probe

`python codec_probe.py` requires FFmpeg with lavfi, libvpx and libopus. The script generates a 10-second moving test card and a mono 500 Hz tone, encodes in memory and checks that FFmpeg can decode each result. Local Linux run with FFmpeg 7.1.6, one encoder thread.

| Case | Output kb/s | Encoding wall time ms |
|---|---:|---:|
| MJPEG, quality scale 6 | 2404.3 | 489.7 |
| VP8 real time, 1.2 Mb/s target | 1214.5 | 922.7 |
| PCM, 48 kHz mono, 16-bit | 768.0 | 135.6 |
| Opus VBR, 48 kb/s target, 20 ms | 73.7 | 208.6 |

The trial includes process startup, synthetic source generation, container overhead for IVF and Ogg, and pipe reads. It does not control for perceptual quality. The test card differs from the transport noise image. The figures cannot establish WebRTC latency or battery efficiency.

Keep JPEG and PCM as the interoperable phone protocol for the preview. VP8 and Opus reduced payload here and took more encoder time. The PC-to-phone screen and audio feature negotiates WebRTC directly. Evaluate phone hardware encoding, quality, loss recovery and CPU on the intended devices before changing the capture protocol.

## Congestion and field checks

The browser lowers JPEG quality under pressure, skips busy frames, and bounds its outbound socket backlog. The receiver isolates camera and microphone writes. For a slow output it keeps one waiting frame and up to four 20 ms audio blocks. It skips queued samples older than 100 ms, counts skipped output samples on the dashboard and discards pending data on stop. An in-progress native call still has to return. The queues do not correct drift between hardware clocks.

For each [physical run](HARDWARE.md), record the profile, resolution, actual FPS, motion Hz, payload rate, adapter skips and process CPU. Test idle tether and a simultaneous user-approved data transfer. Use an independent time reference and synchronized flash and click to measure actual capture-to-output delay and lip sync at the beginning and after 30 minutes. Record p50 and p95 across repeated events, battery level and charging state, thermal warnings and any throttling. Keep raw recordings private. Mark unavailable readings explicitly. The 720p30 and live call latency targets remain open.
