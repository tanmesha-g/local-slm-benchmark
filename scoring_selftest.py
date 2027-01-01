"""Checks the scoring code with hand-written example answers, before any model is involved."""
import json

from slmbench.scoring import score_answer

with open("data/benchmark_tests.json", encoding="utf-8") as f:
    TESTS = {t["test_id"]: t for t in json.load(f)["tests"]}

# (test_id, example answer, should it pass?)
CASES = [
    ("GEN-CLS-01", "negative", True),
    ("GEN-CLS-01", "Negative.", True),
    ("GEN-CLS-01", "The sentiment is negative", False),
    ("FIN-CLS-01", "INV-102", True),
    ("FIN-CLS-01", "INV-103", False),
    ("KNW-05", "MT 103", True),
    ("KNW-01", "pacs.008.001.08", True),
    ("KNW-01", "pacs.009", False),
    ("GEN-EXT-03", '{"rating": 3, "battery_hours": 4, "would_recommend": false}', True),
    ("GEN-EXT-03", '```json\n{"rating": 3, "battery_hours": 4, "would_recommend": false}\n```', True),
    ("GEN-EXT-03", '{"rating": 3, "battery_hours": "4", "would_recommend": false}', False),
    ("GEN-EXT-03", 'Here you go: {"rating": 3}', False),
    ("FIN-JSON-03", '{"payee_name": "Hilltop Housing Society", "amount": 5000, "currency": "INR", '
                    '"frequency": "monthly", "start_date": "2026-02-01", "end_date": null}', True),
    ("GEN-INS-01", "- Better heart health\n- More energy\n- Improved mood", True),
    ("GEN-INS-01", "Here are three:\n- Better heart health\n- More energy\n- Improved mood", False),
    ("GEN-INS-02", "the deep blue ocean stretches far beyond the horizon", True),
    ("GEN-INS-02", "The deep blue ocean stretches far beyond the horizon", False),
    ("GEN-INS-03", "apple, banana, cherry, mango", True),
    ("GEN-INS-03", "mango, apple, banana, cherry", False),
    ("GEN-RSN-01", "3 pens cost 36 and 2 notebooks cost 90.\nAnswer: 126", True),
    ("GEN-RSN-01", "Answer: 126 rupees", True),
    ("GEN-RSN-01", "The total is 126.", False),
    ("GEN-RSN-03", "B has the shortest journey.\nAnswer: B", True),
]

failures = 0
for test_id, answer, should_pass in CASES:
    result = score_answer(TESTS[test_id], answer)
    ok = result["passed"] == should_pass
    failures += not ok
    print(f"{'OK  ' if ok else 'FAIL'} {test_id:<12} expected pass={should_pass!s:<5} "
          f"got pass={result['passed']!s:<5} score={result['score']}")

summary = score_answer(TESTS["GEN-SUM-01"], "The library will stay open until 10 pm on weekdays from June.")
print("Summary auto-part:", summary["details"])
print()
print("ALL SCORING CHECKS PASSED" if failures == 0 else f"{failures} CHECK(S) FAILED")
