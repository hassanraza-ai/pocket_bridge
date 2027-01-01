# iPhone client source

Experimental SwiftUI sender for iOS 16+, with an XcodeGen project specification in project.yml. Uses system frameworks only. No signing or distribution is configured.

The phone reads the same QR as Android. The server certificate fingerprint and private IPv4 address come from the QR. Only scan the local dashboard of a computer you trust. On devices without a supported VisionKit scanner, enter the full QR payload with its fingerprint. The plain IP address alone is insufficient. Use the separate one-use code and select camera, microphone or motion before sharing. Leaving the foreground ends the session.

For protocol tests run `cat ios/PocketBridge/Wire.swift ios/Tests/Protocol.swift | swift -` at the repository root. The macOS check uses swiftc with -typecheck against the iPhone SDK. Neither job creates a distributable app.

Camera output targets 640 × 480 with portrait letterboxing. Audio converts to 48 kHz mono PCM. Core Motion readings use the common angular and acceleration units. Location, battery and pointer controls are available in supported browser or Android clients only. iOS permissions, network routes, TLS behavior and hardware are unverified.
