import subprocess, sqlite3, os, json, time
db = os.path.expanduser("~/.kage/indexes/kage.db")
marker = f"CHUNK50TEST{int(time.time())}"
body = (marker + " lorem ipsum dolor sit amet consectetur adipiscing elit. ") * 900
note = body[:50000]
r = subprocess.run(["kage", "remember", note, "-y", "-p", "chunk50probe"],
                   input="y\n", capture_output=True, text=True, timeout=120)
subprocess.run(["kage", "reindex"], input="y\n", capture_output=True, text=True, timeout=180)
out = {"marker": marker, "note_len": len(note), "remember_rc": r.returncode}
conn = sqlite3.connect(db)
c = conn.cursor()
c.execute("SELECT id FROM memories ORDER BY rowid DESC LIMIT 1")
row = c.fetchone()
note_id = row[0] if row else None
out["note_id"] = note_id
c.execute("PRAGMA table_info(chunks)")
cols = [x[1] for x in c.fetchall()]
out["chunk_cols"] = cols
fk = next((x for x in ("note_id", "memory_id", "source_id", "mem_id") if x in cols), None)
chunk_count = None
if fk and note_id is not None:
    c.execute(f"SELECT COUNT(*) FROM chunks WHERE {fk}=?", (note_id,))
    chunk_count = c.fetchone()[0]
out["fk_col"] = fk
out["chunk_count"] = chunk_count
try:
    c.execute("SELECT COUNT(*) FROM memory_fts WHERE memory_fts MATCH ?", (marker,))
    out["fts_match_rows"] = c.fetchone()[0]
except Exception as e:
    out["fts_match_rows"] = f"err:{e}"
conn.close()
passed = (r.returncode == 0 and chunk_count is not None and chunk_count > 1)
out["verdict"] = "PASS" if passed else "FAIL"
print(json.dumps(out, indent=2))
raise SystemExit(0 if passed else 1)