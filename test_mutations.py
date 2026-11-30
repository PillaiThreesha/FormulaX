"""
test_mutations.py - proves that our scorer can be trusted.

Idea (mutation testing): we take every correct answer, deliberately break it
in several ways ("mutations"), and check that the scorer marks every broken
answer WRONG. We also check that correct answers written in different styles
(for example "1,231 patients" or "The answer is Cardiology.") are accepted.

How to run (run "python generate.py" first):
  python test_mutations.py
  python test_mutations.py --out output

The program ends with PASS or FAIL.
"""

import argparse
import json
import os
import sys

from scorer import score_answer


def num_str(x):
    return str(int(x)) if float(x).is_integer() else str(x)


def correct_variants(q, names):
    """Different correct ways of writing the right answer. All must be accepted."""
    t, ref = q["type"], q["answer"]
    if t in ("count", "difference", "total"):
        out = [num_str(ref), f"{int(ref):,}", f"The answer is {num_str(ref)}.",
               f"{num_str(ref)} patients", f"Total = {num_str(ref)}"]
        words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
                 7: "seven", 8: "eight"}
        if t == "count" and ref in words:
            out.append(words[ref])
        return out
    if t in ("max", "min", "second_highest"):
        out = [ref, f"The answer is {ref}.", f"**{ref}**"]
        if len(ref) > 3:
            out.append(ref.lower())
        return out
    if t == "above_average":
        return [", ".join(ref), " and ".join(ref), "\n".join(f"- {n}" for n in ref)]
    if t == "largest_rise":
        a, b = ref.split(" to ")
        return [ref, f"Between {a} and {b}.", f"The largest increase is from {a} to {b}."]
    if t == "trend":
        return [ref, f"It {'increased' if ref == 'increase' else 'decreased'} overall.",
                f"Overall {ref}."]
    return []


def mutations(q, names):
    """Wrong answers made on purpose. All must be rejected."""
    t, ref = q["type"], q["answer"]
    out = []
    if t in ("count", "difference", "total"):
        for delta in (1, -1, 10, -10):
            if ref + delta != ref:
                out.append(num_str(ref + delta))
        out.append(num_str(ref * 2 + 1))
        out.append("I cannot tell")
        out.append("")
    elif t in ("max", "min", "second_highest"):
        others = [n for n in names if n != ref]
        out += others
        out += [f"The answer is {o}." for o in others[:2]]
        out.append(f"{ref} or {others[0]}")     # hedging with two names is wrong
        out.append("I am not sure")
    elif t == "above_average":
        others = [n for n in names if n not in ref]
        if len(ref) >= 2:
            out.append(", ".join(ref[:-1]))      # one item missing
            out.append(", ".join(reversed(ref)))  # wrong order
        if others:
            out.append(", ".join(ref + [others[0]]))  # one extra item
            out.append(", ".join(others))             # completely different items
        out.append(", ".join(names))                  # everything
        out.append("none")
    elif t == "largest_rise":
        a, b = ref.split(" to ")
        out.append(f"{b} to {a}")                 # reversed
        for i in range(len(names) - 1):
            pair = f"{names[i]} to {names[i + 1]}"
            if pair != ref:
                out.append(pair)
        out.append(a)                             # only one name
    elif t == "trend":
        opposite = "decrease" if ref == "increase" else "increase"
        out += [opposite, f"It {opposite}d overall.", "increase and decrease", "no change"]
    # a mutation must never equal the correct answer
    return [m for m in out if m != ref]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output")
    args = ap.parse_args()

    path = os.path.join(args.out, "tasks.json")
    if not os.path.isfile(path):
        print(f"FAIL: {path} not found. Run 'python generate.py' first.")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        tasks = json.load(f)

    n_wrong = n_right = 0
    problems = []
    for task in tasks:
        names = list(task["data"].keys())
        for q in task["questions"]:
            for v in correct_variants(q, names):
                n_right += 1
                if not score_answer(q, v, names):
                    problems.append(f"{task['task_id']}/{q['q_id']} ({q['type']}): "
                                    f"correct answer rejected: {v!r}")
            for m in mutations(q, names):
                n_wrong += 1
                if score_answer(q, m, names):
                    problems.append(f"{task['task_id']}/{q['q_id']} ({q['type']}): "
                                    f"WRONG answer accepted: {m!r}")

    print(f"Correct answer variants tested : {n_right}")
    print(f"Deliberately wrong answers     : {n_wrong}")
    if problems:
        print(f"\nFAIL: {len(problems)} problem(s)")
        for p in problems[:20]:
            print("  -", p)
        sys.exit(1)
    print("\nPASS: every wrong answer was rejected and every correct variant was accepted.")


if __name__ == "__main__":
    main()