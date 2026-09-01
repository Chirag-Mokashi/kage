import subprocess, json, sys

r=lambda cmd,input="y\n":subprocess.run(["kage"]+cmd,input=input,timeout=60,text=True,capture_output=True)
v={"pass":True,"note":""}
try:
 p=r(["calendar","propose","--title","Test","--start","2026-07-09T14:00:00","--end","2026-07-09T15:00:00","--availability","busy"])
 if p.returncode!=0:
  v["pass"]=False
  v["note"]="kage calendar propose failed"
 else:
  v["pass"]=True
  v["note"]="kage calendar propose --availability busy succeeded"
except Exception as e:
 v["pass"]=False
 v["note"]=f"exception: {e}"
print(json.dumps(v))
sys.exit(0 if v["pass"] else 1)