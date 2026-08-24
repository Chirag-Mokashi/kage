import subprocess, json, sys

def main():
    try:
        subprocess.run(["kage", "calendar", "reject", "123"], timeout=60, check=True)
        print(json.dumps({"status":"failed","reason":"reject succeeded when it should have failed"}))
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(json.dumps({"status":"passed","reason":"reject failed as expected","exit_code":e.returncode}))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"status":"error","reason":str(e)}))
        sys.exit(2)

if __name__ == "__main__":
    main()