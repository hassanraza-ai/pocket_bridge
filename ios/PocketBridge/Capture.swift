import AVFoundation
import CoreImage
import CoreMotion
import UIKit

struct Features {
    var video = false
    var front = false
    var audio = false
    var motion = false
    var any: Bool { video || audio || motion }
}

enum CaptureError: Error { case camera, audio, motion }

final class Capture: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    let camera = AVCaptureSession()
    private let videoQueue = DispatchQueue(label: "PocketBridge.camera")
    private let imageContext = CIContext()
    private var lastFrame = -Double.infinity
    private let motion = CMMotionManager()
    private var timer: Timer?
    private var engine: AVAudioEngine?
    private var usingAudio = false
    private let link: Transport
    private let failed: () -> Void

    init(link: Transport, failed: @escaping () -> Void) {
        self.link = link
        self.failed = failed
    }

    func start(_ features: Features) throws {
        if features.video { try startCamera(front: features.front) }
        if features.audio { try startAudio() }
        if features.motion { try startMotion() }
    }

    private func startCamera(front: Bool) throws {
        camera.automaticallyConfiguresApplicationAudioSession = false
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video,
                                                   position: front ? .front : .back)
        else { throw CaptureError.camera }
        let source = try AVCaptureDeviceInput(device: device)
        let output = AVCaptureVideoDataOutput()
        guard camera.canSetSessionPreset(.vga640x480), camera.canAddInput(source) else {
            throw CaptureError.camera
        }
        camera.sessionPreset = .vga640x480
        camera.addInput(source)
        output.alwaysDiscardsLateVideoFrames = true
        output.setSampleBufferDelegate(self, queue: videoQueue)
        guard camera.canAddOutput(output) else { throw CaptureError.camera }
        camera.addOutput(output)
        if let connection = output.connection(with: .video), connection.isVideoOrientationSupported {
            connection.videoOrientation = .portrait
        }
        videoQueue.async { [weak self] in
            self?.camera.startRunning()
            if self?.camera.isRunning == false { self?.failed() }
        }
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput sample: CMSampleBuffer,
                       from connection: AVCaptureConnection) {
        let now = CMSampleBufferGetPresentationTimeStamp(sample).seconds
        guard now - lastFrame >= 0.063, let buffer = CMSampleBufferGetImageBuffer(sample) else { return }
        lastFrame = now
        let image = CIImage(cvPixelBuffer: buffer)
        let scale = min(640 / image.extent.width, 480 / image.extent.height)
        let sized = image.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        let centered = sized.transformed(by: CGAffineTransform(translationX: 320 - sized.extent.midX,
                                                                y: 240 - sized.extent.midY))
        let canvas = centered.composited(over: CIImage(color: .black))
            .cropped(to: CGRect(x: 0, y: 0, width: 640, height: 480))
        guard let frame = imageContext.createCGImage(canvas, from: canvas.extent),
              let jpeg = UIImage(cgImage: frame).jpegData(compressionQuality: 0.74) else { return }
        link.send(Data([1]) + jpeg)
    }

    private func startMotion() throws {
        guard motion.isAccelerometerAvailable || motion.isGyroAvailable else { throw CaptureError.motion }
        motion.accelerometerUpdateInterval = 0.02
        motion.gyroUpdateInterval = 0.02
        if motion.isAccelerometerAvailable { motion.startAccelerometerUpdates() }
        if motion.isGyroAvailable { motion.startGyroUpdates() }
        timer = Timer.scheduledTimer(withTimeInterval: 0.02, repeats: true) { [weak self] _ in
            guard let self else { return }
            let accel = self.motion.accelerometerData.map { [$0.acceleration.x, $0.acceleration.y, $0.acceleration.z] }
            let gyro = self.motion.gyroData.map { [$0.rotationRate.x, $0.rotationRate.y, $0.rotationRate.z] }
            if let packet = Wire.motion(ProcessInfo.processInfo.systemUptime * 1000,
                                        acceleration: accel, gyro: gyro) {
                self.link.send(packet)
            }
        }
    }

    private func startAudio() throws {
        let audio = AVAudioSession.sharedInstance()
        try audio.setCategory(.record, mode: .measurement)
        try audio.setActive(true)
        usingAudio = true
        let recorder = AVAudioEngine()
        let input = recorder.inputNode
        let format = input.outputFormat(forBus: 0)
        guard format.channelCount > 0, format.sampleRate > 0,
              let target = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 48000,
                                         channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: format, to: target)
        else { throw CaptureError.audio }
        var blocks = AudioBlocks()
        input.installTap(onBus: 0, bufferSize: 960, format: format) { [weak self] buffer, _ in
            guard let self else { return }
            let capacity = AVAudioFrameCount(ceil(Double(buffer.frameLength) * 48000 / format.sampleRate)) + 128
            guard let pcm = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: capacity) else { return }
            var supplied = false
            var error: NSError?
            let result = converter.convert(to: pcm, error: &error) { _, status in
                if supplied {
                    status.pointee = .noDataNow
                    return nil
                }
                supplied = true
                status.pointee = .haveData
                return buffer
            }
            guard result != .error, let samples = pcm.int16ChannelData else {
                self.failed()
                return
            }
            blocks.append(Data(bytes: samples[0], count: Int(pcm.frameLength) * 2)) {
                self.link.send($0)
            }
        }
        engine = recorder
        try recorder.start()
    }

    func stop() {
        timer?.invalidate()
        motion.stopAccelerometerUpdates()
        motion.stopGyroUpdates()
        engine?.inputNode.removeTap(onBus: 0)
        engine?.stop()
        if usingAudio { try? AVAudioSession.sharedInstance().setActive(false) }
        videoQueue.async { [camera] in camera.stopRunning() }
    }
}
