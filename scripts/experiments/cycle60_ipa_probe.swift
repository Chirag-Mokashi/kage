// Cycle 60 -- probes whether AVSpeechSynthesisIPANotationAttribute actually fixes
// mispronunciation of kage's own vocabulary ("okiro", "kage") on the Premium voice.
// Diagnostic scaffolding, not shipped product surface. Triggered by Chirag asking about
// custom-vocabulary training after noticing macOS 27's Siri personalization -- this tests
// the real programmatic mechanism (AVSpeechSynthesisIPANotationAttribute) rather than the
// legacy [[inpt PHON]] bracket syntax already confirmed dead via live `say` tests same session.
import Foundation
import AVFoundation

final class Runner: NSObject, AVSpeechSynthesizerDelegate {
    let synth = AVSpeechSynthesizer()
    var done = false

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        done = true
    }

    func run(outPath: String, voiceId: String) {
        let attributed = NSMutableAttributedString(string: "Say okiro to wake kage up.")
        // IPA per WWDC18 session 236 guidance -- respell for OUR utterance's exact substrings.
        let okiroRange = (attributed.string as NSString).range(of: "okiro")
        let kageRange = (attributed.string as NSString).range(of: "kage")
        attributed.addAttribute(
            NSAttributedString.Key(rawValue: AVSpeechSynthesisIPANotationAttribute),
            value: "oʊˈkiːroʊ", range: okiroRange)
        attributed.addAttribute(
            NSAttributedString.Key(rawValue: AVSpeechSynthesisIPANotationAttribute),
            value: "ˈkɑːdʒeɪ", range: kageRange)

        let utterance = AVSpeechUtterance(attributedString: attributed)
        utterance.voice = AVSpeechSynthesisVoice(identifier: voiceId)

        synth.delegate = self
        // Write to file via write(_:toBufferCallback:) since we just need the audio, not timing.
        var buffers: [AVAudioPCMBuffer] = []
        var format: AVAudioFormat? = nil
        synth.write(utterance) { buffer in
            if let pcm = buffer as? AVAudioPCMBuffer {
                if format == nil { format = pcm.format }
                if pcm.frameLength > 0 { buffers.append(pcm) }
            }
        }

        let deadline = Date().addingTimeInterval(10)
        while !done && Date() < deadline {
            RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.02))
        }
        Thread.sleep(forTimeInterval: 0.3)  // let remaining buffers land

        guard let fmt = format else {
            print("RESULT: NO_AUDIO")
            return
        }
        let totalFrames = buffers.reduce(0) { $0 + $1.frameLength }
        guard let outFile = try? AVAudioFile(
            forWriting: URL(fileURLWithPath: outPath),
            settings: fmt.settings) else {
            print("RESULT: FILE_WRITE_FAILED")
            return
        }
        for buf in buffers {
            try? outFile.write(from: buf)
        }
        print("RESULT: wrote \(totalFrames) frames to \(outPath)")
    }
}

let args = CommandLine.arguments
let outPath = args.count > 1 ? args[1] : "/tmp/ipa_test.caf"
let voiceId = args.count > 2 ? args[2] : "com.apple.voice.premium.en-US.Ava"

let runner = Runner()
runner.run(outPath: outPath, voiceId: voiceId)
