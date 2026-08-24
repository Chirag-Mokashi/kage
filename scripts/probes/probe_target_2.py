import subprocess
import json
import sys

def main():
	try:
		process_ask = subprocess.run(
			["kage", "ask", "test question", "--cloud", "--provider", "groq"],
			capture_output=True,
			text=True,
			timeout=60
		)
		process_recall = subprocess.run(
			["kage", "recall", "test question"],
			capture_output=True,
			text=True,
			timeout=60
		)

		ask_response = process_ask.stdout
		recall_response = process_recall.stdout

		answer_present_in_ask = "Answers:" in ask_response
		answer_present_in_recall = "Answers:" in recall_response

		verdict = {
			"test_case": "recall_vs_ask_differential",
			"result": {
				"ask_response_has_answers": answer_present_in_ask,
				"recall_response_has_answers": answer_present_in_recall,
				"responses_match": answer_present_in_ask == answer_present_in_recall
			},
			"differential_test_error": False,
			"error_messages": []
		}

		if answer_present_in_ask != answer_present_in_recall:
			verdict["result"]["responses_match"] = False
			verdict["result"]["differential_test_error"] = True
			verdict["error_messages"].append(
				"Divergent behavior detected: 'kage ask' and 'kage recall' produced inconsistent answer presentation"
			)

		print(json.dumps(verdict, indent=2))
		sys.exit(0 if verdict["result"]["responses_match"] else 1)

	except subprocess.CalledProcessError as e:
		print(json.dumps({
			"error": f"Command failed with exit code {e.returncode}",
			"stdout": e.stdout,
			"stderr": e.stderr
		}), indent=2)
		sys.exit(1)
	except Exception as e:
		print(json.dumps({
			"error": str(e),
			"traceback": sys.exc_info()[2]
		}), indent=2)
		sys.exit(1)

if __name__ == "__main__":
	main()
