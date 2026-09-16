"""Cycle 60 TTS backend evaluation -- word error rate scoring (docs §5.1, the metamorphic loop).

Diagnostic scaffolding, not shipped product surface. Standard Levenshtein-distance WER over
whitespace-tokenized, lowercased, punctuation-stripped words -- the same normalization the
STT engine's own output already needs (SpeechAnalyzer adds punctuation the reference text may
or may not have).
"""

import re


def normalize(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    return text.split()


def word_error_rate(reference: str, hypothesis: str) -> dict:
    """Returns {wer, ref_word_count, sub, del, ins} via standard DP edit-distance on words."""
    ref = normalize(reference)
    hyp = normalize(hypothesis)

    if len(ref) == 0:
        return {"wer": 0.0 if len(hyp) == 0 else 1.0, "ref_word_count": 0, "sub": 0, "del": 0, "ins": len(hyp)}

    # standard Levenshtein DP, tracking operation counts via backtrace
    n, m = len(ref), len(hyp)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref[i - 1] == hyp[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])

    # backtrace to count sub/del/ins separately
    i, j = n, m
    sub = del_ = ins = 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and ref[i - 1] == hyp[j - 1]:
            i, j = i - 1, j - 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            sub += 1
            i, j = i - 1, j - 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            del_ += 1
            i -= 1
        else:
            ins += 1
            j -= 1

    return {
        "wer": dp[n][m] / n,
        "ref_word_count": n,
        "sub": sub, "del": del_, "ins": ins,
    }


if __name__ == "__main__":
    # self-check: not a framework test, the smallest thing that fails if the logic breaks
    cases = [
        ("hello world", "hello world", 0.0),
        ("hello world", "hello there world", 1 / 2),  # 1 insertion / 2 ref words
        ("kage routes queries", "cage routes queries", 1 / 3),  # 1 substitution
        ("", "", 0.0),
        ("test", "", 1.0),
    ]
    for ref, hyp, expected in cases:
        result = word_error_rate(ref, hyp)
        assert abs(result["wer"] - expected) < 1e-9, f"FAIL: wer({ref!r}, {hyp!r}) = {result['wer']}, expected {expected}"
    print("OK: all WER self-checks pass")
