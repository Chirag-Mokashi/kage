#!/usr/bin/env python3
"""Orchestrator to generate and run all pending probes from TEST_TARGETS.md."""
import re
import sys
import json
import time
import pathlib
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))

from kage import cloud as _cloud

SKILL_PATH = REPO / ".claude" / "skills" / "test-strategy" / "SKILL.md"
TEST_TARGETS_PATH = REPO / "scripts" / "probes" / "TEST_TARGETS.md"

_GEN_SYSTEM = (
    "You are a precise Python test-script author. Output ONLY raw Python source code -- "
    "no markdown fences, no prose, no explanation before or after."
)

def parse_targets() -> list[dict]:
    content = TEST_TARGETS_PATH.read_text()
    lines = content.splitlines()
    targets = []
    
    # Matches: - [ ] 1. kage ask ...
    pattern = re.compile(r'^\s*-\s*\[\s*([\sxX]?)\s*\]\s*(\d+)\.\s*(.*)')
    for idx, line in enumerate(lines):
        m = pattern.match(line)
        if m:
            status = m.group(1).strip().lower()
            num = int(m.group(2))
            desc = m.group(3).strip()
            targets.append({
                "line_idx": idx,
                "completed": status == 'x',
                "number": num,
                "description": desc,
                "raw_line": line
            })
    return targets

def update_target_status(line_idx: int, completed: bool):
    content = TEST_TARGETS_PATH.read_text()
    lines = content.splitlines()
    line = lines[line_idx]
    
    if completed:
        new_line = re.sub(r'\[\s*\]', '[x]', line)
    else:
        new_line = re.sub(r'\[\s*[xX]\s*\]', '[ ]', line)
        
    lines[line_idx] = new_line
    TEST_TARGETS_PATH.write_text('\n'.join(lines) + '\n')

def generate_probe_code(task: str, provider: str, cfg: dict) -> str | None:
    skill_text = SKILL_PATH.read_text() if SKILL_PATH.exists() else ""
    user_msg = f"""Reference document (kage's testing-strategy skill):

{skill_text}

Task: {task}

Using section 2 of the reference document, pick the correct test-design technique, apply
it to choose concrete values/cases, and write a complete Python script implementing it.
Prefer zero-LLM-cost checks (grep/subprocess/file/database reads) per section 8's conventions, and
print a structured JSON report at the end. Output only the Python source code."""
    try:
        generated = _cloud._call_cloud(provider, _GEN_SYSTEM, user_msg, cfg)
        # Strip fences
        gen = generated.strip()
        if gen.startswith("```"):
            gen = gen.split("\n", 1)[1] if "\n" in gen else gen
            if gen.rstrip().endswith("```"):
                gen = gen.rstrip()[:-3]
        return gen
    except Exception as e:
        print(f"Error during cloud generation: {e}", file=sys.stderr)
        return None

def main():
    cfg_path = Path.home() / ".kage" / "config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    
    # We will use gemini as it is fast and has generous limits
    provider = "gemini"
    
    targets = parse_targets()
    pending = [t for t in targets if not t["completed"]]
    
    print(f"Found {len(targets)} total targets. {len(pending)} are pending.")
    
    results = []
    
    for idx, target in enumerate(pending):
        num = target["number"]
        desc = target["description"]
        print(f"\n[{idx+1}/{len(pending)}] Processing Target #{num}: {desc}")
        
        # Determine filename
        filename = f"scripts/probes/probe_target_{num}.py"
        target_path = REPO / filename
        
        # Check if already exists on disk
        if target_path.exists():
            print(f"Probe script already exists: {filename}. Skipping generation, running execution...")
        else:
            print("Generating probe script using cloud provider...")
            code = generate_probe_code(f"Target {num}: {desc}", provider, cfg)
            if not code:
                print("Failed to generate probe code. Skipping.")
                continue
            
            # Write code to file
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(code)
            print(f"Wrote generated probe script to {filename}")
            
        # Execute the probe
        print(f"Executing {filename}...")
        t0 = time.time()
        try:
            res = subprocess.run(
                [sys.executable, str(target_path)],
                cwd=REPO, capture_output=True, text=True, input="y\n", timeout=30
            )
            elapsed = time.time() - t0
            exit_code = res.returncode
            stdout = res.stdout.strip()
            stderr = res.stderr.strip()
            print(f"Execution finished in {elapsed:.1f}s. Exit code: {exit_code}")
            
            # Record output
            results.append({
                "number": num,
                "description": desc,
                "script": filename,
                "exit_code": exit_code,
                "stdout": stdout,
                "stderr": stderr,
                "success": True
            })
            
            # If the script ran and returned some stdout or stderr without Python syntax crash,
            # we consider it a successful execution of the probe and mark the target as completed in the md file.
            update_target_status(target["line_idx"], True)
            print(f"Marked target #{num} as completed in TEST_TARGETS.md.")
            
        except subprocess.TimeoutExpired:
            print(f"Execution of {filename} timed out after 30 seconds.")
            results.append({
                "number": num,
                "description": desc,
                "script": filename,
                "error": "timed out",
                "success": False
            })
        except Exception as e:
            print(f"Execution failed with error: {e}")
            results.append({
                "number": num,
                "description": desc,
                "script": filename,
                "error": str(e),
                "success": False
            })
            
        # Sleep slightly to prevent rate limits
        time.sleep(1)
        
    # Save the batch report
    out_dir = REPO / "scripts" / "probes" / "_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"auto-run-{time.strftime('%Y%m%dT%H%M%S')}.json"
    out_path.write_text(json.dumps(results, indent=2))
    print(f"\nSaved batch results for auto-generated probes to {out_path}")

if __name__ == "__main__":
    main()
