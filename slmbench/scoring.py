"""Automatic scoring of model answers. Every function here is deterministic:
the same answer always gets the same score. Human rubric scores are kept separately."""
import json
import re

FENCE_PATTERN = re.compile(r"^```[a-zA-Z]*\s*\n(.*)\n```$", re.DOTALL)


# ---------- small helpers ----------

def normalise_text(text):
    """Lowercase, trim spaces, and strip surrounding quotes, backticks and a final full stop."""
    text = text.strip().strip("`'\"").strip()
    if text.endswith("."):
        text = text[:-1]
    return text.strip().lower()


def values_match(expected, actual):
    """Compare one expected value with the model's value (text ignores case and outer spaces)."""
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        return actual is expected
    if isinstance(expected, (int, float)):
        return isinstance(actual, (int, float)) and not isinstance(actual, bool) \
            and float(actual) == float(expected)
    if isinstance(expected, str):
        return isinstance(actual, str) and normalise_text(actual) == normalise_text(expected)
    return False


def compare_fields(expected, actual):
    """Count correct 'leaf' values in a (possibly nested) JSON answer. Returns (correct, total)."""
    if isinstance(expected, dict):
        correct, total = 0, 0
        for key, exp_value in expected.items():
            act_value = actual.get(key) if isinstance(actual, dict) else None
            c, t = compare_fields(exp_value, act_value)
            correct, total = correct + c, total + t
        return correct, total
    if isinstance(expected, list):
        correct, total = 0, 0
        for i, exp_item in enumerate(expected):
            act_item = actual[i] if isinstance(actual, list) and i < len(actual) else None
            c, t = compare_fields(exp_item, act_item)
            correct, total = correct + c, total + t
        return correct, total
    return (1 if values_match(expected, actual) else 0), 1


def parse_json(answer):
    """Try strict parsing, then lenient (only removing a surrounding Markdown code fence)."""
    text = answer.strip()
    try:
        return json.loads(text), True, True
    except json.JSONDecodeError:
        pass
    match = FENCE_PATTERN.match(text)
    if match:
        try:
            return json.loads(match.group(1)), False, True
        except json.JSONDecodeError:
            pass
    return None, False, False


# ---------- one function per scoring method ----------

def score_exact_label(test, answer):
    expected = normalise_text(test["expected"])
    given = normalise_text(answer)
    if test["category"] == "knowledge":
        expected = expected.replace(" ", "")
        given = given.replace(" ", "")
        correct = given == expected or given.startswith(expected + ".")  # e.g. pacs.008.001.08
    else:
        correct = given == expected
    return {"score": 1.0 if correct else 0.0, "passed": correct,
            "details": {"expected": test["expected"], "given": answer.strip()}}


def score_json_fields(test, answer):
    data, strict_ok, lenient_ok = parse_json(answer)
    if not lenient_ok:
        return {"score": 0.0, "passed": False,
                "details": {"strict_json_valid": False, "lenient_json_valid": False,
                            "keys_exact": False, "fields_correct": 0,
                            "fields_total": compare_fields(test["expected"], None)[1]}}
    correct, total = compare_fields(test["expected"], data)
    keys_exact = isinstance(data, dict) and set(data.keys()) == set(test["expected"].keys())
    accuracy = correct / total
    return {"score": accuracy, "passed": accuracy == 1.0 and keys_exact,
            "details": {"strict_json_valid": strict_ok, "lenient_json_valid": lenient_ok,
                        "keys_exact": keys_exact, "fields_correct": correct, "fields_total": total}}


def check_rule(rule, value, answer):
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    if rule == "bullet_count":
        return sum(1 for line in lines if line.startswith("- ")) == value
    if rule == "line_count":
        return len(lines) == value
    if rule == "all_lowercase":
        return answer == answer.lower()
    if rule == "max_words":
        return len(answer.split()) <= value
    if rule == "must_include":
        return value.lower() in answer.lower()
    if rule in ("comma_list_count", "comma_list_alphabetical"):
        items = [item.strip().lower().rstrip(".") for item in answer.strip().split(",") if item.strip()]
        if rule == "comma_list_count":
            return len(items) == value
        return items == sorted(items)
    raise ValueError(f"Unknown rule: {rule}")


def score_rule_checks(test, answer):
    results = {r["rule"]: check_rule(r["rule"], r["value"], answer) for r in test["expected"]["rules"]}
    passed_count = sum(results.values())
    return {"score": passed_count / len(results), "passed": passed_count == len(results),
            "details": {"rules": results}}


def extract_final_answer(answer):
    """Return the text after the last 'Answer:' in the reply, or None if it is missing."""
    matches = re.findall(r"answer\s*:\s*(.+)", answer, flags=re.IGNORECASE)
    return matches[-1].strip() if matches else None


def score_final_answer(test, answer):
    given = extract_final_answer(answer)
    expected = test["expected"]
    if given is None:
        correct = False
    elif re.fullmatch(r"-?\d+(\.\d+)?", expected):
        number = re.search(r"-?\d[\d,]*(\.\d+)?", given)
        correct = number is not None and float(number.group().replace(",", "")) == float(expected)
    else:
        correct = normalise_text(given) == normalise_text(expected)
    return {"score": 1.0 if correct else 0.0, "passed": correct,
            "details": {"expected": expected, "given": given, "answer_line_found": given is not None}}


def score_human_rubric_auto_part(test, answer):
    """Only the automatic part of a summary score: the word limit. The rubric is scored by a human."""
    words = len(answer.split())
    within = words <= test["expected"]["max_words"]
    return {"score": None, "passed": None,
            "details": {"word_count": words, "within_word_limit": within, "needs_human_review": True}}


SCORERS = {
    "exact_label": score_exact_label,
    "json_fields": score_json_fields,
    "rule_checks": score_rule_checks,
    "final_answer": score_final_answer,
    "human_rubric": score_human_rubric_auto_part,
}


def score_answer(test, answer):
    """Score one answer with the method named in the test."""
    return SCORERS[test["scoring_method"]](test, answer)
