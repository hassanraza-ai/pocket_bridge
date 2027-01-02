# iPhone client source

Experimental SwiftUI sender for iOS 16+, with an XcodeGen project specification in project.yml. Uses system frameworks only. The v0.5.0-alpha release provides an ARM64 Simulator build only. No signing identity is configured for physical iPhones.

## Simulator and physical devices

On Apple silicon, open an iPhone simulator in Xcode. Extract the verified [Simulator ZIP](https://github.com/hassanraza-ai/pocket_bridge/releases/download/v0.5.0-alpha/PocketBridge-0.5.0-alpha-ios-simulator-arm64.zip) and use `xcrun simctl install booted PocketBridge.app` from the extracted folder. The simulator does not establish camera, sensor or mobile network compatibility.

To use a real device, generate the Xcode project with XcodeGen in the ios directory, open PocketBridge.xcodeproj and select a development team and an available bundle identifier under Signing & Capabilities. Build for your own device in Xcode. This project has no public signed IPA.

## Connect

The phone reads the same QR as Android. The server certificate fingerprint and private IPv4 address come from the QR. Only scan the local dashboard of a computer you trust. On devices without a supported VisionKit scanner, enter the full QR payload with its fingerprint. The plain IP address alone is insufficient. Use the separate one-use code and select camera, microphone or motion before sharing. Leaving the foreground ends the session.

For protocol tests run `cat ios/PocketBridge/Wire.swift ios/Tests/Protocol.swift | swift -` at the repository root. The macOS check uses swiftc with -typecheck against the iPhone SDK. The separate Apple development workflow also compiles an unsigned device build and packages the simulator app.

Camera output targets 640 × 480 with portrait letterboxing. Audio converts to 48 kHz mono PCM. Core Motion readings use the common angular and acceleration units. Location, battery and pointer controls are available in supported browser or Android clients only. iOS permissions, network routes, TLS behavior and hardware are unverified.
