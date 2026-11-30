"""
check.py - tests the output of generate.py.

It runs these kinds of checks:
  1. STRUCTURE : every task has an image file, data and questions
  2. ANSWERS   : every answer is calculated again from the data and compared
                 (this is written separately from the code in generate.py)
  3. DIFFICULTY: hard tasks must not show values, must only contain questions
                 that can be answered visually, and their values must be
                 spaced far enough apart
  4. REPEAT    : runs generate.py twice with the same seed and checks
                 that the output is exactly the same

How to run (run "python generate.py" first):
  python check.py
  python check.py --out output
  python check.py --skip-repeat     (skips the repeatability test)
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

CHART_TYPES = {"bar", "line", "pie"}
# question types that can be answered from a chart with no value labels
VISUAL_TYPES = {"count", "max", "min", "second_highest", "trend", "largest_rise"}


def recompute(task):
    """Work out the correct answers again from the ground-truth data (a different way)."""
    data = task["data"]
    names = list(data.keys())
    vals = list(data.values())
    by_high = sorted(data.items(), key=lambda kv: -kv[1])

    steps = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
    rise = None
    if steps and max(steps) > 0 and steps.count(max(steps)) == 1:
        i = steps.index(max(steps))
        rise = f"{names[i]} to {names[i + 1]}"

    return {
        "count": len(names),
        "max": by_high[0][0],
        "min": by_high[-1][0],
        "second_highest": by_high[1][0],
        "total": sum(vals),
        # answer follows the left-to-right order of the chart (the dict keeps that order)
        "above_average": [n for n in names if data[n] * len(vals) > sum(vals)],
        "trend": "increase" if vals[-1] > vals[0] else "decrease",
        "largest_rise": rise,
    }


def check_task(task, out_dir, errors):
    tid = task["task_id"]
    data = task["data"]
    vals = list(data.values())

    # --- 1. STRUCTURE ---
    img_path = os.path.join(out_dir, task["image"])
    if not os.path.isfile(img_path) or os.path.getsize(img_path) == 0:
        errors.append(f"{tid}: image file is missing or empty ({task['image']})")

    if task["chart_type"] not in CHART_TYPES:
        errors.append(f"{tid}: unknown chart type '{task['chart_type']}'")

    if len(set(vals)) != len(vals):
        errors.append(f"{tid}: the data has a tie (two equal values), so an answer may be ambiguous")

    max_items = 6 if task["chart_type"] == "pie" else 8
    if not (3 <= len(vals) <= max_items):
        errors.append(f"{tid}: number of items is {len(vals)} (it must be between 3 and {max_items})")

    if not task["questions"]:
        errors.append(f"{tid}: no questions")

    # --- 3. DIFFICULTY ---
    if task["difficulty"] == "hard":
        if task["labels_shown"]:
            errors.append(f"{tid}: a hard task must not show value labels")
        ordered = sorted(vals)
        gaps = [b - a for a, b in zip(ordered, ordered[1:])]
        if gaps and min(gaps) < task["min_gap"]:
            errors.append(f"{tid}: values are too close for a hard task (smallest gap {min(gaps)})")
        for q in task["questions"]:
            if q["type"] not in VISUAL_TYPES:
                errors.append(f"{tid}/{q['q_id']}: question type '{q['type']}' needs exact numbers, "
                              f"but this chart has no value labels")
    elif not task["labels_shown"]:
        errors.append(f"{tid}: an easy task must show value labels")

    # --- 2. ANSWERS ---
    expected = recompute(task)
    for q in task["questions"]:
        t = q["type"]
        if t in ("trend", "largest_rise") and task["chart_type"] != "line":
            errors.append(f"{tid}/{q['q_id']}: '{t}' questions belong to line charts only")
            continue
        if t == "difference":
            # find the two item names inside the question text
            found = [n for n in data if re.search(rf"\b{re.escape(n)}\b", q["question"])]
            if len(found) != 2:
                errors.append(f"{tid}/{q['q_id']}: could not find 2 item names in the difference question")
                continue
            exp = abs(data[found[0]] - data[found[1]])
        else:
            exp = expected.get(t)
            if exp is None:
                errors.append(f"{tid}/{q['q_id']}: unknown or unclear question type '{t}'")
                continue
        if q["answer"] != exp:
            errors.append(
                f"{tid}/{q['q_id']} ({t}): stored answer is {q['answer']!r} "
                f"but the correct answer is {exp!r}"
            )


def repeat_test(errors):
    """Same seed -> same tasks.json? (repeatability, which the judges will test)"""
    here = os.path.dirname(os.path.abspath(__file__))
    gen = os.path.join(here, "generate.py")
    with tempfile.TemporaryDirectory() as tmp:
        outs = []
        for name in ("run1", "run2"):
            out = os.path.join(tmp, name)
            r = subprocess.run(
                [sys.executable, gen, "--n", "10", "--seed", "123", "--out", out],
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                errors.append(f"REPEAT: generate.py failed: {r.stderr[-300:]}")
                return
            with open(os.path.join(out, "tasks.json"), encoding="utf-8") as f:
                outs.append(f.read())
        if outs[0] != outs[1]:
            errors.append("REPEAT: the same seed gave different output on two runs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output")
    ap.add_argument("--skip-repeat", action="store_true")
    args = ap.parse_args()

    path = os.path.join(args.out, "tasks.json")
    if not os.path.isfile(path):
        print(f"FAIL: {path} not found. Run 'python generate.py' first.")
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        tasks = json.load(f)

    errors = []
    for task in tasks:
        check_task(task, args.out, errors)

    n_q = sum(len(t["questions"]) for t in tasks)
    n_hard = sum(1 for t in tasks if t["difficulty"] == "hard")
    kinds = {}
    for t in tasks:
        kinds[t["chart_type"]] = kinds.get(t["chart_type"], 0) + 1
    print(f"Tasks checked : {len(tasks)}  ({n_hard} hard, {len(tasks) - n_hard} easy)")
    print(f"Chart types   : {kinds}")
    print(f"Questions     : {n_q}")

    if not args.skip_repeat:
        repeat_test(errors)
        print("Repeat test   : done")

    if errors:
        print(f"\nFAIL: {len(errors)} problem(s)")
        for e in errors[:20]:
            print("  -", e)
        sys.exit(1)

    print("\nPASS: all answers match the data, all images exist, and the difficulty rules hold.")


if __name__ == "__main__":
    main()