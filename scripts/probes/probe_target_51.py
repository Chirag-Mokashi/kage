import subprocess, json, uuid, sys
tag = uuid.uuid4().hex[:8]
marker = f"emojitest{tag}"
content = f"{marker} note with emoji 🎉🔥 and unicode café résumé 日本語 ✅"
r1 = subprocess.run(["kage", "remember", content, "-p", marker, "-y"],
                    input="y\n", capture_output=True, text=True, timeout=60)
r2 = subprocess.run(["kage", "recall", marker, "-p", marker],
                    input="y\n", capture_output=True, text=True, timeout=60)
out = r2.stdout
emojis = ["🎉", "🔥", "café", "résumé", "日本語", "✅"]
found = {e: (e in out) for e in emojis}
marker_found = marker in out
all_unicode_ok = all(found.values())
verdict = "PASS" if (r1.returncode == 0 and r2.returncode == 0 and marker_found and all_unicode_ok) else "FAIL"
result = {
    "target": "51 remember emoji/unicode round-trip",
    "verdict": verdict,
    "remember_exit": r1.returncode,
    "recall_exit": r2.returncode,
    "marker_found": marker_found,
    "unicode_found": found,
    "recall_stdout_snippet": out[:400],
}
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if verdict == "PASS" else 1)