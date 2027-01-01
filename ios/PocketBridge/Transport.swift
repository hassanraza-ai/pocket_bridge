import Foundation
import CryptoKit
import Security

final class PinnedTrust: NSObject, URLSessionTaskDelegate {
    let desktop: Desktop

    init(_ desktop: Desktop) {
        self.desktop = desktop
    }

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        let space = challenge.protectionSpace
        guard space.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              space.host == desktop.address, space.port == 8443,
              let trust = space.serverTrust,
              let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate],
              let leaf = chain.first else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        let pin = SHA256.hash(data: SecCertificateCopyData(leaf) as Data)
            .map { String(format: "%02x", $0) }.joined()
        let policy = SecPolicyCreateSSL(true, desktop.address as CFString)
        guard pin == desktop.fingerprint,
              SecTrustSetPolicies(trust, policy) == errSecSuccess,
              SecTrustSetNetworkFetchAllowed(trust, false) == errSecSuccess,
              SecTrustSetAnchorCertificates(trust, [leaf] as CFArray) == errSecSuccess,
              SecTrustSetAnchorCertificatesOnly(trust, true) == errSecSuccess,
              SecTrustEvaluateWithError(trust, nil) else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(trust: trust))
    }
}

/// One connection per explicit sharing gesture. No cookies or reconnects.
final class Transport {
    private let session: URLSession
    private let socket: URLSessionWebSocketTask
    private let lock = NSLock()
    private var pendingBytes = 0
    private var closed = false
    private let onFailure: () -> Void

    init(_ peer: Desktop, onFailure: @escaping () -> Void) {
        self.onFailure = onFailure
        let config = URLSessionConfiguration.ephemeral
        config.httpCookieStorage = nil
        config.urlCredentialStorage = nil
        config.timeoutIntervalForRequest = 15
        let client = URLSession(configuration: config, delegate: PinnedTrust(peer), delegateQueue: nil)
        session = client
        var request = URLRequest(url: URL(string: "wss://\(peer.address):8443/ws")!)
        request.setValue(peer.origin, forHTTPHeaderField: "Origin")
        socket = client.webSocketTask(with: request)
        socket.maximumMessageSize = 256
    }

    func pair(_ code: String) async throws {
        socket.resume()
        try await socket.send(.string(code))
        guard case .string("ready") = try await socket.receive() else {
            throw URLError(.userAuthenticationRequired)
        }
    }

    func ping() async throws { try await socket.send(.string("ping")) }

    func waitForPong() async throws {
        guard case .string("pong") = try await socket.receive() else {
            throw URLError(.badServerResponse)
        }
    }

    func send(_ packet: Data) {
        lock.lock()
        let limit = packet.first == 1 ? 32768 : 131072
        guard !closed, pendingBytes < limit else {
            lock.unlock()
            return
        }
        pendingBytes += packet.count
        lock.unlock()
        let count = packet.count
        socket.send(.data(packet)) { [weak self] error in
            guard let self else { return }
            self.lock.lock()
            self.pendingBytes -= count
            let failed = !self.closed && error != nil
            self.lock.unlock()
            if failed { self.onFailure() }
        }
    }

    func stop() {
        lock.lock()
        closed = true
        lock.unlock()
        socket.cancel(with: .normalClosure, reason: nil)
        session.invalidateAndCancel()
    }
}
