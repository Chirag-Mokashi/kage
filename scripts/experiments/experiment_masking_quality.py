"""Measures whether masking personal values changes answer quality, comparing three arms
named real, surrogate and placeholder, across two local models. This is a research spike
rather than a shipped test."""

import json
import time
import urllib.request
from pathlib import Path
from experiment_fm_name_detector import ask_fm
def render(case: dict, arm: str) -> str:
    return case["template"].format(*[entity[arm] for entity in case["entities"]])

def expected_answer(case: dict, arm: str) -> str:
    if "answer_entity" in case:
        idx = case["answer_entity"]
        return case["entities"][idx][arm]
    if "answer_literal" in case:
        return case["answer_literal"]
    if "answer_from_entity" in case:
        idx = case["answer_from_entity"]
        value = case["entities"][idx][arm]
        transform = case.get("answer_transform", "")
        if transform == "last4":
            return value[-4:]
        if transform == "localpart":
            return value.split("@")[0]
        return value
    return ""


def grade(case: dict, arm: str, response: str) -> bool:
    response = response.lower()
    expected = expected_answer(case, arm).lower()
    if not expected:
        return False
    if expected not in response:
        return False
    if "answer_entity" not in case:
        return True
    answer_entity = case["answer_entity"]
    for idx, entity in enumerate(case["entities"]):
        if idx != answer_entity:
            entity_value = entity[arm].lower()
            if entity_value in response:
                return False
    return True

def ask_ollama(prompt: str, model: str = "qwen3:14b", timeout: float = 120.0) -> tuple[str, float, str | None]:
    start = time.monotonic()
    try:
        url = "http://localhost:11434/api/generate"
        data = json.dumps({
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {"num_ctx": 16384}
        }).encode("utf-8")
        req = urllib.request.Request(url, data, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
            return (result["response"].strip(), time.monotonic() - start, None)
    except Exception as e:
        return ("", time.monotonic() - start, str(e))

def main(runs: int = 3) -> dict:
    file_path = Path(__file__).parent / "masking_corpus.json"
    if not file_path.exists():
        return {"error": "masking_corpus.json not found"}
    with open(file_path, "r") as f:
        data = json.load(f)
    cases = data["cases"]
    subjects = {"fm": ask_fm, "qwen3": ask_ollama}
    arms = ["real", "surrogate", "placeholder"]
    rows = []
    for case in cases:
        for subject_name, subject_func in subjects.items():
            for arm in arms:
                prompt = render(case, arm) + "\n\n" + case["question"]
                responses = []
                for _ in range(runs):
                    reply, elapsed, error = subject_func(prompt)
                    responses.append(reply)
                correct_runs = 0
                first_response = responses[0]
                for response in responses:
                    correct_runs += grade(case, arm, response)
                fraction = round(correct_runs / runs, 3)
                agreed = all(response == first_response for response in responses)
                row = {
                    "id": case["id"],
                    "kind": case["kind"],
                    "subject": subject_name,
                    "arm": arm,
                    "correct_runs": correct_runs,
                    "runs": runs,
                    "fraction": fraction,
                    "agreed": agreed
                }
                rows.append(row)
    summary = {"accuracy": {}, "positive_control": {}, "negative_control": {}}
    subject_data = {}
    for subject_name in subjects:
        subject_data[subject_name] = {"real": [], "surrogate": [], "placeholder": []}
    for row in rows:
        subject_name = row["subject"]
        arm = row["arm"]
        kind = row["kind"]
        fraction = row["fraction"]
        subject_data[subject_name][arm].append((kind, fraction))
    for subject_name in subjects:
        accuracy_data = {}
        positive_control_data = {}
        negative_control_data = {}
        for arm in arms:
            arm_data = subject_data[subject_name][arm]
            non_control_data = [(kind, fraction) for kind, fraction in arm_data if kind not in ["positive_control", "negative_control"]]
            if non_control_data:
                mean_fraction = round(sum(fraction for _, fraction in non_control_data) / len(non_control_data), 3)
            else:
                mean_fraction = 0.0
            accuracy_data[arm] = mean_fraction
            positive_control_fractions = [fraction for kind, fraction in arm_data if kind == "positive_control"]
            if positive_control_fractions:
                mean_positive_control = round(sum(positive_control_fractions) / len(positive_control_fractions), 3)
            else:
                mean_positive_control = 0.0
            positive_control_data[arm] = {"mean": mean_positive_control}
            negative_control_fractions = [fraction for kind, fraction in arm_data if kind == "negative_control"]
            if negative_control_fractions:
                mean_negative_control = round(sum(negative_control_fractions) / len(negative_control_fractions), 3)
            else:
                mean_negative_control = 0.0
            negative_control_data[arm] = {"mean": mean_negative_control}
        summary["accuracy"][subject_name] = accuracy_data
        positive_control_means = [positive_control_data[arm]["mean"] for arm in arms]
        positive_control_data["holds"] = all(mean == 0.0 for mean in positive_control_means[1:]) and positive_control_means[0] > 0.0
        summary["positive_control"][subject_name] = positive_control_data
        negative_control_means = [negative_control_data[arm]["mean"] for arm in arms]
        negative_control_data["spread"] = round(max(negative_control_means) - min(negative_control_means), 3)
        summary["negative_control"][subject_name] = negative_control_data
    return {"summary": summary, "rows": rows}


CASE_A = {"kind": "ordering", "entities": [{"real": "Ann Lee", "surrogate": "Bo Fox", "placeholder": "[PERSON_1]"}, {"real": "Cid Ray", "surrogate": "Dee Vos", "placeholder": "[PERSON_2]"}], "template": "{0} wrote. {1} replied.", "question": "Who replied?", "answer_entity": 1}
CASE_B = {"kind": "positive_control", "entities": [{"real": "884102337", "surrogate": "551940286", "placeholder": "[ID_1]"}], "template": "The number is {0}.", "question": "last four?", "answer_from_entity": 0, "answer_transform": "last4"}
CASE_C = {"kind": "negative_control", "entities": [{"real": "Ann Lee", "surrogate": "Bo Fox", "placeholder": "[PERSON_1]"}], "template": "{0} paid 40 dollars.", "question": "how much?", "answer_literal": "40"}
MCHECKS = [("render real", render(CASE_A, "real"), "Ann Lee wrote. Cid Ray replied."), ("render placeholder", render(CASE_A, "placeholder"), "[PERSON_1] wrote. [PERSON_2] replied."), ("expected entity", expected_answer(CASE_A, "surrogate"), "Dee Vos"), ("expected literal", expected_answer(CASE_C, "placeholder"), "40"), ("expected last4", expected_answer(CASE_B, "real"), "2337"), ("expected localpart", expected_answer({"kind": "positive_control", "entities": [{"real": "abc@x.edu", "surrogate": "def@y.org", "placeholder": "[EMAIL_1]"}], "template": "{0}", "question": "localpart?", "answer_from_entity": 0, "answer_transform": "localpart"}, "real"), "abc"), ("grade right entity", grade(CASE_A, "real", "Cid Ray"), True), ("grade wrong entity", grade(CASE_A, "real", "Ann Lee"), False), ("grade hedged", grade(CASE_A, "real", "either Ann Lee or Cid Ray"), False), ("grade empty expected", grade({"kind": "ordering", "entities": [], "template": "x", "question": "empty?"}, "real", "anything"), False), ("grade transform keeps full value", grade(CASE_B, "real", "the last four digits of 884102337 are 2337"), True), ("grade literal with name present", grade(CASE_C, "real", "Ann Lee paid 40"), True), ("grade missing answer", grade(CASE_C, "real", "nothing relevant here"), False), ("grade wrong number", grade(CASE_C, "real", "the amount was 99 dollars"), False)]

def mselfcheck() -> dict:
    passed = 0
    failed = []
    for name, actual, expected in MCHECKS:
        if actual == expected:
            passed += 1
        else:
            failed.append(name)
    return {"passed": passed, "failed": failed, "ok": len(failed) == 0}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
