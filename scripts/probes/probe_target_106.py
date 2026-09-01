import subprocess, json, os, sys

try:
    r = subprocess.run(
        ["kage", "websearch", "status"],
        capture_output=True,
        text=True,
        timeout=30,
        input="y\n",
    )
    if r.returncode != 0:
        print(json.dumps({"code":"websearch_status_failed","message":"kage websearch status returned non-zero","details":{"stdout":r.stdout,"stderr":r.stderr}}))
        sys.exit(1)
    if "SearXNG reachable" not in r.stdout or "websearch arm configured" not in r.stdout:
        print(json.dumps({"code":"websearch_status_missing","message":"kage websearch status output missing expected indicators","details":{"stdout":r.stdout}}))
        sys.exit(1)
    r = subprocess.run(
        ["kage", "ask", "--cloud", "--always-ask", "search the web for the current time in London"],
        capture_output=True,
        text=True,
        timeout=60,
        input="y\n",
    )
    if r.returncode != 0:
        print(json.dumps({"code":"websearch_ask_failed","message":"kage ask --cloud returned non-zero","details":{"stdout":r.stdout,"stderr":r.stderr}}))
        sys.exit(1)
    if "Sources:" not in r.stdout and "Sources" not in r.stdout:
        print(json.dumps({"code":"websearch_ask_missing_sources","message":"kage ask --cloud output missing Sources block","details":{"stdout":r.stdout}}))
        sys.exit(1)
    print(json.dumps({"code":"websearch_arm_ok","message":"websearch arm responded correctly to cloud ask with Sources","details":{}}))
except subprocess.TimeoutExpired as e:
    print(json.dumps({"code":"websearch_timeout","message":"kage ask --cloud timed out","details":{"cmd":e.cmd}}))
    sys.exit(1)
except Exception as e:
    print(json.dumps({"code":"websearch_unexpected_error","message":"unexpected exception during test","details":{"exception":str(e)}}))
    sys.exit(2)