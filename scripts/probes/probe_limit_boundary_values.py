import subprocess
import json
import time

# Define the boundary values to test
limit_values = [-1, 0, 1, 5, 999]

# Define the command template
cmd_template = 'uv run kage ask --limit {{limit}} --provider ollama "probe test -- ignore"'

results = []

for limit in limit_values:
    cmd = cmd_template.replace("{{limit}}", str(limit))
    try:
        # Run the command with a timeout of 60 seconds
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        # Check if the command failed (e.g., due to a traceback)
        if 'Traceback' in result.stderr:
            success = False
            error = result.stderr.strip()
        else:
            success = True
            error = ''
        
        # Store the result
        results.append({
            'limit': limit,
            'success': success,
            'error': error
        })
    except subprocess.CalledProcessError as e:
        results.append({
            'limit': limit,
            'success': False,
            'error': str(e)
        })
    except subprocess.TimeoutExpired:
        results.append({
            'limit': limit,
            'success': False,
            'error': 'Command timed out after 60 seconds'
        })

# Print the results as a JSON report
print(json.dumps(results, indent=2))
