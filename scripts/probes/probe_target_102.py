import json, os, shutil, subprocess, tempfile, sys

def main():
    verdict = {"ok": False, "reason": "no fixture"}
    tmp = tempfile.mkdtemp(prefix="kage_migrate_test_")
    try:
        src = os.environ.get("KAGE_HOME")
        if not src or not os.path.isdir(src):
            print(json.dumps(verdict))
            return
        dst = os.path.join(tmp, "kage_home")
        shutil.copytree(src, dst, symlinks=True)
        env = os.environ.copy()
        env["KAGE_HOME"] = dst
        p = subprocess.run(["kage", "migrate"], cwd=dst, env=env, timeout=60, capture_output=True, text=True)
        if p.returncode != 0:
            verdict = {"ok": False, "reason": "migrate failed", "stderr": p.stderr}
        else:
            verdict = {"ok": True, "reason": "migrate succeeded"}
    except Exception as e:
        verdict = {"ok": False, "reason": f"exception: {e}"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(verdict))
    sys.exit(0 if verdict["ok"] else 1)

if __name__ == "__main__":
    main()