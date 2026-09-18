// Cycle 60 C3a -- AVSpeechSynthesizer.speak(_:) cancellation timing (docs §3, §7.C).
// Diagnostic scaffolding, not shipped product surface. Adapted from the original
// avss_speak_probe.swift (2026-08-15 pre-pitch probing, Compact-only) to accept a voice
// identifier arg so the same probe re-runs cleanly at Premium tier once downloaded.
//
// Usage: cycle60_avss_speak <text> <cancelAfterSeconds> [voiceIdentifier]
// Default voice matches the original Compact-tier probe for direct comparability.
import Foundation
import AVFoundation

final class Runner: NSObject, AVSpeechSynthesizerDelegate {
    let synth = AVSpeechSynthesizer()
    var startTime: Date = Date()
    var done = false
    var cancelFireTime: Double = -1
    var finishFireTime: Double = -1
    var startFireTime: Double = -1

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance) {
        startFireTime = Date().timeIntervalSince(startTime)
        FileHandle.standardError.write("[delegate] didStart at \(startFireTime)s\n".data(using: .utf8)!)
    }
    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        cancelFireTime = Date().timeIntervalSince(startTime)
        FileHandle.standardError.write("[delegate] didCancel at \(cancelFireTime)s\n".data(using: .utf8)!)
        done = true
    }
    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        finishFireTime = Date().timeIntervalSince(startTime)
        FileHandle.standardError.write("[delegate] didFinish at \(finishFireTime)s\n".data(using: .utf8)!)
        done = true
    }

    func run(text: String, cancelAfter: Double, voiceId: String) {
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(identifier: voiceId)
        synth.delegate = self
        startTime = Date()
        synth.speak(utterance)

        DispatchQueue.main.asyncAfter(deadline: .now() + cancelAfter) {
            let requestTime = Date().timeIntervalSince(self.startTime)
            FileHandle.standardError.write("[action] requesting stopSpeakingAtBoundary(.immediate) at \(requestTime)s, isSpeaking=\(self.synth.isSpeaking)\n".data(using: .utf8)!)
            let ok = self.synth.stopSpeaking(at: .immediate)
            let ackTime = Date().timeIntervalSince(self.startTime)
            FileHandle.standardError.write("[action] stopSpeaking returned \(ok) synchronously at \(ackTime)s\n".data(using: .utf8)!)
        }
    }
}

let args = CommandLine.arguments
let text = args.count > 1 ? args[1] : "default text"
let cancelAfter = args.count > 2 ? Double(args[2])! : 1.5
let voiceId = args.count > 3 ? args[3] : "com.apple.voice.compact.en-US.Samantha"

let runner = Runner()
runner.run(text: text, cancelAfter: cancelAfter, voiceId: voiceId)

let deadline = Date().addingTimeInterval(15)
while !runner.done && Date() < deadline {
    RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.02))
}
if !runner.done { print("RESULT: TIMEOUT") }
else { print("RESULT: start_t=\(runner.startFireTime) cancel_fire_t=\(runner.cancelFireTime) finish_fire_t=\(runner.finishFireTime)") }
