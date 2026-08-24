import subprocess
import sys
import json
import uuid

identity = f"invalid-{uuid.uuid4().hex[:8]}"
try:
    proc = subprocess.run(
        ["kage", "use", identity],
        capture_output=True,
        text=True,
        timeout=60,
    )
except subprocess.TimeoutExpired:
    result = {"test": "kage use invalid identity", "status": "fail", "reason": "timeout"}
    print(json.dumps(result))
    sys.exit(1)
except Exception as e:
    result = {"test": "kage use invalid identity", "status": "fail", "reason": str(e)}
    print(json.dumps(result))
    sys.exit(1)

if proc.returncode != 0:
    result = {"test": "kage use invalid identity", "status": "pass"}
else:
    result = {"test": "kage use invalid identity", "status": "fail", "reason": "expected non-zero exit, got 0"}
print(json.dumps(result))
if result["status"] != "pass":
    sys.exit(1)