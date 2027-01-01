import SwiftUI
import AVFoundation
import VisionKit
import Vision

@MainActor
final class Phone: ObservableObject {
    @Published var desktop: Desktop?
    @Published var code = ""
    @Published var features = Features()
    @Published var status = "Scan your computer's QR code"
    @Published var busy = false
    @Published var preview: AVCaptureSession?
    @Published var scanning = false
    private var sessionID: UUID?
    private var capture: Capture?
    private var transport: Transport?
    private var watchdog: Task<Void, Never>?
    private var heartbeat: Task<Void, Never>?

    func scan() async {
        guard !busy else { return }
        guard DataScannerViewController.isSupported,
              await AVCaptureDevice.requestAccess(for: .video),
              DataScannerViewController.isAvailable else {
            status = "Scanner unavailable. Paste the QR address from your computer."
            return
        }
        scanning = true
    }

    func select(_ text: String) {
        guard !busy else { return }
        scanning = false
        code = ""
        desktop = Desktop(qr: text.trimmingCharacters(in: .whitespacesAndNewlines))
        status = desktop.map { "Computer at " + $0.address } ?? "Invalid PocketBridge QR"
    }

    private func arm(_ id: UUID) {
        watchdog?.cancel()
        watchdog = Task { [weak self] in
            do { try await Task.sleep(nanoseconds: 15_000_000_000) } catch { return }
            self?.end(id, "Computer stopped responding")
        }
    }

    func start() async {
        guard !busy, let target = desktop, let token = Wire.code(code), features.any else { return }
        let selected = features
        let id = UUID()
        sessionID = id
        busy = true
        code = ""
        status = "Checking permissions…"
        if selected.video {
            guard await AVCaptureDevice.requestAccess(for: .video) else {
                end(id, "Camera permission denied")
                return
            }
        }
        guard sessionID == id else { return }
        if selected.audio {
            guard await AVCaptureDevice.requestAccess(for: .audio) else {
                end(id, "Microphone permission denied")
                return
            }
        }
        guard sessionID == id else { return }
        status = "Connecting to " + target.address
        let link = Transport(target) { [weak self] in
            Task { @MainActor in self?.end(id, "Connection lost") }
        }
        transport = link
        arm(id)
        do {
            try await link.pair(token)
            guard sessionID == id else { return }
            let hardware = Capture(link: link) { [weak self] in
                Task { @MainActor in self?.end(id, "Capture interrupted") }
            }
            capture = hardware
            try hardware.start(selected)
            if selected.video { preview = hardware.camera }
            UIApplication.shared.isIdleTimerDisabled = true
            status = "Sharing with " + target.address
            arm(id)
            heartbeat = Task { [weak self] in
                do {
                    while !Task.isCancelled {
                        try await Task.sleep(nanoseconds: 5_000_000_000)
                        try await link.ping()
                    }
                } catch { self?.end(id, "Disconnected") }
            }
            while sessionID == id {
                try await link.waitForPong()
                if sessionID == id { arm(id) }
            }
        } catch is CaptureError {
            end(id, "Selected hardware unavailable")
        } catch {
            end(id, "Connection ended. Check the network, QR and current code.")
        }
    }

    private func end(_ id: UUID, _ reason: String) {
        guard sessionID == id else { return }
        sessionID = nil
        watchdog?.cancel()
        heartbeat?.cancel()
        transport?.stop()
        transport = nil
        preview = nil
        capture?.stop()
        capture = nil
        UIApplication.shared.isIdleTimerDisabled = false
        busy = false
        status = reason
    }

    func stop() {
        code = ""
        if let id = sessionID { end(id, "Sharing stopped") }
    }
}

struct Preview: UIViewRepresentable {
    let camera: AVCaptureSession
    final class Surface: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
    }

    func makeUIView(context: Context) -> Surface {
        let view = Surface()
        (view.layer as? AVCaptureVideoPreviewLayer)?.videoGravity = .resizeAspect
        return view
    }

    func updateUIView(_ view: Surface, context: Context) {
        (view.layer as? AVCaptureVideoPreviewLayer)?.session = camera
    }
}

struct Scanner: UIViewControllerRepresentable {
    let result: (String) -> Void

    final class Delegate: NSObject, DataScannerViewControllerDelegate {
        var result: ((String) -> Void)?
        init(_ result: @escaping (String) -> Void) { self.result = result }

        func dataScanner(_ scanner: DataScannerViewController, didAdd added: [RecognizedItem],
                         allItems: [RecognizedItem]) {
            for item in added {
                if case .barcode(let code) = item, let value = code.payloadStringValue {
                    scanner.stopScanning()
                    result?(value)
                    result = nil
                    return
                }
            }
        }
    }
    func makeCoordinator() -> Delegate { Delegate(result) }

    func makeUIViewController(context: Context) -> DataScannerViewController {
        let scanner = DataScannerViewController(recognizedDataTypes: [.barcode(symbologies: [.qr])],
                                                 recognizesMultipleItems: false)
        scanner.delegate = context.coordinator
        DispatchQueue.main.async {
            do { try scanner.startScanning() }
            catch { context.coordinator.result?("") }
        }
        return scanner
    }

    func updateUIViewController(_ scanner: DataScannerViewController, context: Context) {}
    static func dismantleUIViewController(_ scanner: DataScannerViewController, coordinator: Delegate) {
        scanner.stopScanning()
        coordinator.result = nil
    }
}

@main
struct PocketBridgeApp: App {
    @Environment(\.scenePhase) private var phase
    @StateObject private var phone = Phone()
    @State private var address = ""

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                Form {
                    Section {
                        Text(phone.status).foregroundStyle(.secondary)
                        if phone.busy {
                            Button("Stop sharing", role: .destructive) { phone.stop() }
                            if let camera = phone.preview {
                                Preview(camera: camera).frame(height: 240)
                            }
                        } else {
                            Button("Scan computer QR") { Task { await phone.scan() } }
                            DisclosureGroup("Enter QR address manually") {
                                TextField("Full QR address with fingerprint", text: $address)
                                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                                Button("Use address") { phone.select(address); address = "" }
                            }
                            SecureField("One-use code", text: $phone.code)
                                .textInputAutocapitalization(.never).autocorrectionDisabled()
                        }
                    }
                    Section("Share while this app is open") {
                        Toggle("Camera", isOn: $phone.features.video)
                        if phone.features.video { Toggle("Front camera", isOn: $phone.features.front) }
                        Toggle("Microphone", isOn: $phone.features.audio)
                        Toggle("Motion sensors", isOn: $phone.features.motion)
                    }.disabled(phone.busy)
                    if !phone.busy {
                        Button("Start sharing") { Task { await phone.start() } }
                            .disabled(phone.desktop == nil || Wire.code(phone.code) == nil || !phone.features.any)
                    }
                }
                .navigationTitle("PocketBridge")
                .sheet(isPresented: $phone.scanning) {
                    ZStack(alignment: .topTrailing) {
                        Scanner(result: phone.select)
                        Button("Cancel") { phone.scanning = false }
                            .buttonStyle(.borderedProminent).padding()
                    }
                }
                .onChange(of: phase) { newPhase in
                    if newPhase == .background {
                        phone.scanning = false
                        phone.stop()
                    }
                }
                .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { _ in
                    if phone.busy && phone.features.audio { phone.stop() }
                }
            }
        }
    }
}
