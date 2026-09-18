// Cycle 60 TTS evaluation -- real SpeechAnalyzer transcriber, used as the metamorphic-loop
// measuring instrument (docs/cycle-60-tts-backend-evaluation.md §5.1). No app bundle, no
// authorization request needed -- confirmed 2026-08-04, reconfirmed throughout this cycle.
// Diagnostic scaffolding (scripts/experiments/), not shipped product surface.
//
// build:  swiftc -O -parse-as-library cycle60_transcribe.swift -o cycle60_transcribe
// usage:  cycle60_transcribe <path.wav>   -- prints one line of JSON to stdout

import Foundation
import Speech
import AVFoundation

@main
struct Transcribe {
    static func main() async {
        guard CommandLine.arguments.count > 1 else {
            print("{\"error\": \"usage: cycle60_transcribe <path.wav>\"}")
            exit(1)
        }
        let path = CommandLine.arguments[1]
        let url = URL(fileURLWithPath: path)

        let locale = Locale(identifier: "en-US")
        guard await SpeechTranscriber.supportedLocales.contains(where: { $0.identifier(.bcp47) == locale.identifier(.bcp47) }) else {
            print("{\"error\": \"locale not supported\"}")
            exit(1)
        }

        let transcriber = SpeechTranscriber(locale: locale, preset: .transcription)

        if let request = try? await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
            try? await request.downloadAndInstall()
        }

        let analyzer = SpeechAnalyzer(modules: [transcriber])

        guard let audioFile = try? AVAudioFile(forReading: url) else {
            print("{\"error\": \"could not open audio file: \(path)\"}")
            exit(1)
        }

        let start = Date()

        let resultsTask = Task {
            var full = ""
            do {
                for try await result in transcriber.results {
                    full += String(result.text.characters) + " "
                }
            } catch {
                FileHandle.standardError.write("[stream error] \(error)\n".data(using: .utf8)!)
            }
            return full
        }

        do {
            if let lastSample = try await analyzer.analyzeSequence(from: audioFile) {
                try await analyzer.finalizeAndFinish(through: lastSample)
            } else {
                try await analyzer.finalizeAndFinishThroughEndOfInput()
            }
        } catch {
            // Class G includes empty/whitespace/near-silent audio -- this is an expected,
            // not exceptional, path, so it reports as data (empty transcript), not a crash.
            print("{\"transcript\": \"\", \"elapsed_s\": \(Date().timeIntervalSince(start)), \"note\": \"analysis error, treated as empty: \(error)\"}")
            exit(0)
        }

        let full = await resultsTask.value
        let elapsed = Date().timeIntervalSince(start)
        let escaped = full
            .replacingOccurrences(of: "\\", with: "\\\\")
            .replacingOccurrences(of: "\"", with: "\\\"")
            .replacingOccurrences(of: "\n", with: "\\n")

        print("{\"transcript\": \"\(escaped)\", \"elapsed_s\": \(elapsed)}")
    }
}
