import json
import os
import shutil
import subprocess
import tempfile

def main():
    verdict = {
        "test": "kage init from scratch",
        "outcome": "pass",
        "details": {}
    }

    # Create a throwaway KAGE_HOME
    with tempfile.TemporaryDirectory() as tmpdir:
        kage_home = os.path.join(tmpdir, ".kage")
        os.environ["KAGE_HOME"] = kage_home

        try:
            # Run kage init
            result = subprocess.run(
                ["kage", "init"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=60,
                input="y\n"
            )

            verdict["details"]["init_stdout"] = result.stdout
            verdict["details"]["init_stderr"] = result.stderr
            verdict["details"]["init_returncode"] = result.returncode

            # Verify directory structure
            expected_dirs = [
                os.path.join(kage_home, "config"),
                os.path.join(kage_home, "memory"),
                os.path.join(kage_home, "index")
            ]

            dirs_exist = [os.path.isdir(d) for d in expected_dirs]
            verdict["details"]["directory_structure_ok"] = all(dirs_exist)

            # Verify config file
            config_file = os.path.join(kage_home, "config", "config.toml")
            verdict["details"]["config_file_exists"] = os.path.isfile(config_file)

            # Verify init succeeded
            if result.returncode != 0:
                verdict["outcome"] = "fail"
                verdict["details"]["reason"] = "init command failed"

        except subprocess.TimeoutExpired:
            verdict["outcome"] = "fail"
            verdict["details"]["reason"] = "init command timed out"
        except Exception as e:
            verdict["outcome"] = "fail"
            verdict["details"]["reason"] = str(e)

    print(json.dumps(verdict, indent=2))
    exit(0 if verdict["outcome"] == "pass" else 1)

if __name__ == "__main__":
    main()