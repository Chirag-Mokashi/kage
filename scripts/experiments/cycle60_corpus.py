"""Cycle 60 TTS backend evaluation -- the 91-item text corpus (docs/cycle-60-tts-backend-evaluation.md §4).

Diagnostic scaffolding, not shipped product surface -- thrown away once the D10 decision
locks, per the same reasoning already applied to scripts/probes/. Generates corpus.json.

Classes A-H, sized by equivalence partitioning (test-strategy skill), not padded to a round
number. C1's exact 10-item subsample (one per class + F, G doubled) is flagged separately.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent

# Class A -- short day-to-day commands, real SLURP recordings (ground truth from the corpus)
CLASS_A = [
    "how many unread emails do i have",
    "is there any program for tomorrow evening",
    "the weather updated to the using spb weather it either updates forecasts from intellicast or weathercom both rather poor for my site",
    "when defining words give thesaurus and use in a sentence to make it clearer",
    "what is it today",
    "what is a fjord",
    "what's on my calendar today",
    "remind me to call mom at six",
    "send an email to the team about the deadline",
    "what time is my next meeting",
    "play some music",
    "turn up the volume",
]

# Class B -- kage's own vocabulary, real sentences from Chirag's presentation transcript
CLASS_B = [
    "I want to show you something that I've been building called Kage.",
    "So Kage sits between you and all of those tools as a second layer, a shadow layer.",
    "Scout is a proactive agent, runs independently.",
    "The three agents scout, librarian monitor, all feed into the same memory store.",
    "Stage one runs entirely or locally on Quen 3.",
    "Librarian is an ADK LLM agent with 10 tools.",
    "Item is written to permanent memory as a markdown file, embedded into chroma DB for vector search.",
    "It runs two jobs launch via launchd and observe daemon polls every 5 minutes.",
    "Kage also ships as an MCP server with 4 tools.",
    "It checks for duplicates against existing memory using FTS5 full text search.",
    "You can see it registered here in Antigravity.",
    "Say okiro to wake kage up.",  # synthetic -- "okiro" never occurs in the real transcript, honest gap noted in docs
]

# Class C -- dense external jargon, real sentences from the FOSDEM transcript
CLASS_C = [
    "In JavaScript, double equals will only compare the values after it coerces them into the same type.",
    "Thanks to Ecma Script 2024 standard specification as defined by Ecma 262.",
    "The Python language refers to special method names, also known as double underscores, or dunder.",
    "In C Python, there is the Python Standard Library, and within that, there is documentation for sequence types.",
    "There is an optimization to create a list of integers for you from negative 128 to 127.",
    "If we go done to add on a dict, we can see that it's attribute error.",
    "Json dot stringify will give you a stringy representation of the contents of an object.",
    "We can concatenate an empty string, an empty object, and we know it's an empty string.",
    "An optimization of C Python is to create a list of integers from negative 5 to 256.",
    "If we want to check for numeric equality, then we use double equals.",
    "The primitive of the object starts with a bracket, which is not a number.",
    "In bash, I can use conditions to test values.",
]

# Class D -- voice-stack vocabulary, synthetic (fills the documented real-recording gap)
CLASS_D = [
    "Kokoro synthesizes speech locally using the CoreML execution provider.",
    "Silero VAD detects when someone starts speaking.",
    "Resemblyzer generates a voiceprint embedding for speaker identification.",
    "Pipecat orchestrates the audio pipeline end to end.",
    "SpeechAnalyzer transcribes without requiring authorization.",
    "Parakeet-TDT is an alternative English-only speech recognition model.",
    "The AVSpeechSynthesizer buffer callback delivers audio in a tight burst.",
    "PHONEMIZER_ESPEAK_LIBRARY points the phonemizer at a different dylib.",
]

# Class E -- numbers, versions, dates, drawn from kage's real strings
CLASS_E = [
    "kage is currently at version v0.57.0.",
    "Today's date is 2026-08-15.",
    "The test suite has 1437 tests across 35 files.",
    "The server listens on port 8000 by default.",
    "The context window is 16384 tokens.",
    "That request took 3.5 seconds to complete.",
    "Cycle 59 shipped stages 59 and 59.1.",
    "The meeting is at 11:00 AM at ISEC.",
    "Kokoro's model file is 310.5 megabytes.",
    "The cancellation latency measured 0.4 milliseconds.",
]

# Class F -- markdown contamination, synthetic (integration-seam risk, not an engine test)
CLASS_F = [
    "This is **bold** text that should not be read literally.",
    "Run `kage ask --limit 1` to test this.",
    "Here are the options:\n- First item\n- Second item\n- Third item",
    "See the docs at https://github.com/example/kage for details.",
    "The *italic* word should be spoken normally.",
    "A [link](https://example.com) embedded in a sentence.",
    "```python\ndef add(a, b):\n    return a + b\n```",
    "This has a # heading marker at the start.",
    "Check the `session_turns` table in the database.",
    "> This is a blockquote that should read as plain text.",
]

# Class G -- boundary and adversarial
CLASS_G = [
    "",
    "   ",
    "a",
    "Hello. " * 150,  # 500+ words via repetition
    "😊🎉🍌",
    "日本語のテスト文章です。",
    "مرحبا بكم في كيج",
    "\x00\x01 control characters",
    "\"unmatched quote",
    "'another unmatched quote",
    "((unbalanced parens",
    "consecutive    spaces     everywhere",
]

# Class H -- kage's real answers, sampled from session_turns (2026-08-15, ~/.kage/indexes/kage.db)
CLASS_H = [
    "Your calendar shows no events today, and you have no unread emails. Let me know if you'd like help with anything else!",
    "Here's your full daily briefing: 1. Calendar: No events today. 2. Email: No unread messages in your inbox. 3. Top Technology News: Unable to fetch results due to a CAPTCHA block on Brave Search.",
    "Today's calendar has the following events: 11:00 AM Advisor meeting at ISEC, 3:00 PM Gym downtown, 6:00 PM Call mom at home.",
    "Your calendar shows no events today. This answer is based on the most recent data provided.",
    "Based on the data in your ARM storage, your Gmail inbox has no unread messages. The system reports: No unread messages.",
    "Coffee is a popular beverage known for its caffeine content, which boosts energy and focus.",
    "I cannot perform web searches or access real-time data. My capabilities are limited to the information and tools provided within the system.",
    "I don't have access to your work logs or project details today. The only available data shows your calendar has no events scheduled.",
    "The context provided does not include any information about running or executing files in a scripts slash probes directory.",
    "Hello! How can I assist you today? If you'd like to wake me up or trigger my attention, you can say okiro.",
    "Hello again! How can I assist you today? If you have any questions or need help with something specific, feel free to ask!",
    "I'm sorry, but I do not have access to a file located at slash projects slash kage slash readme dot m d.",
    "Got it! Your favorite color is blue, calm, vibrant, and full of depth. Let me know if you'd like me to incorporate that into anything!",
    "The latest cycle explicitly mentioned in the provided documents is Cycle 28.",
    "I'll remember the word banana for our conversation. Let me know if you'd like to use it later!",
]

CLASSES = {
    "A": CLASS_A,
    "B": CLASS_B,
    "C": CLASS_C,
    "D": CLASS_D,
    "E": CLASS_E,
    "F": CLASS_F,
    "G": CLASS_G,
    "H": CLASS_H,
}

# C1's stratified subsample: one item per class (index 0) + a second item from F and G
# (the two classes docs/cycle-60...md §4 already names as doing "quiet double duty")
C1_SUBSAMPLE_IDX = {
    "A": [0], "B": [0], "C": [0], "D": [0], "E": [0], "H": [0],
    "F": [0, 1],
    "G": [0, 1],
}


def build_corpus():
    items = []
    for cls, texts in CLASSES.items():
        for i, text in enumerate(texts):
            items.append({
                "id": f"{cls}{i+1}",
                "class": cls,
                "text": text,
                "in_c1_subsample": i in C1_SUBSAMPLE_IDX.get(cls, []),
            })
    return items


if __name__ == "__main__":
    corpus = build_corpus()
    total = len(corpus)
    subsample_count = sum(1 for c in corpus if c["in_c1_subsample"])
    out_path = HERE / "cycle60_corpus.json"
    out_path.write_text(json.dumps(corpus, indent=2, ensure_ascii=False))
    print(f"wrote {out_path} -- {total} total items, {subsample_count} in C1 subsample")
    assert total == 91, f"expected 91 items, got {total}"
    assert subsample_count == 10, f"expected 10 in C1 subsample, got {subsample_count}"
    print("OK: counts match docs/cycle-60-tts-backend-evaluation.md §4 and the C1 fix in §3")
