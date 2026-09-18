// Cycle 60 C3b -- AVSpeechSynthesizer.write(_:toBufferCallback:) burst-delivery timing
// (docs §3, §7.B). Diagnostic scaffolding, not shipped product surface. Adapted from the
// original avss_probe.swift (2026-08-15 pre-pitch probing, Compact-only) to accept a voice
// identifier arg so the same probe re-runs cleanly at Premium tier once downloaded.
//
// Usage: cycle60_avss_write <text> [cancelAfterSeconds] [voiceIdentifier]
import Foundation
import AVFoundation

final class Runner: NSObject, AVSpeechSynthesizerDelegate {
    let synth = AVSpeechSynthesizer()
    var callbackTimes: [Double] = []
    var bufferByteCounts: [Int] = []
    var startTime: Date = Date()
    var cancelRequested = false
    var cancelFireTime: Double = -1
    var done = false

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        cancelFireTime = Date().timeIntervalSince(startTime)
        FileHandle.standardError.write("[delegate] didCancel at \(cancelFireTime)s\n".data(using: .utf8)!)
        done = true
    }
    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        FileHandle.standardError.write("[delegate] didFinish at \(Date().timeIntervalSince(startTime))s\n".data(using: .utf8)!)
        done = true
    }

    func run(text: String, cancelAfter: Double?, voiceId: String) {
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(identifier: voiceId)
        synth.delegate = self
        callbackTimes = []
        bufferByteCounts = []
        startTime = Date()

        synth.write(utterance) { buffer in
            let t = Date().timeIntervalSince(self.startTime)
            self.callbackTimes.append(t)
            if let pcm = buffer as? AVAudioPCMBuffer {
                self.bufferByteCounts.append(Int(pcm.frameLength))
                FileHandle.standardError.write("[buffer] t=\(String(format: "%.4f", t))s frames=\(pcm.frameLength)\n".data(using: .utf8)!)
            } else {
                self.bufferByteCounts.append(0)
            }
        }

        if let cancelAfter = cancelAfter {
            DispatchQueue.main.asyncAfter(deadline: .now() + cancelAfter) {
                let requestTime = Date().timeIntervalSince(self.startTime)
                FileHandle.standardError.write("[action] requesting stopSpeakingAtBoundary(.immediate) at \(requestTime)s\n".data(using: .utf8)!)
                let ok = self.synth.stopSpeaking(at: .immediate)
                FileHandle.standardError.write("[action] stopSpeaking returned \(ok)\n".data(using: .utf8)!)
            }
        }
    }
}

let args = CommandLine.arguments
let text = args.count > 1 ? args[1] : "This is a test of streaming synthesis and cancellation behavior for kage's voice pipeline evaluation."
let cancelAfter: Double? = args.count > 2 ? Double(args[2]) : nil
let voiceId = args.count > 3 ? args[3] : "com.apple.voice.compact.en-US.Samantha"

let runner = Runner()
runner.run(text: text, cancelAfter: cancelAfter, voiceId: voiceId)

let deadline = Date().addingTimeInterval(15)
while !runner.done && Date() < deadline {
    RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.02))
}

if !runner.done {
    print("RESULT: TIMEOUT -- neither didFinish nor didCancel fired within 15s")
} else {
    print("RESULT: callbacks=\(runner.callbackTimes.count) first_callback_t=\(runner.callbackTimes.first ?? -1) last_callback_t=\(runner.callbackTimes.last ?? -1) cancel_fire_t=\(runner.cancelFireTime)")
}
