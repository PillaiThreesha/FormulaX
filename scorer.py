"""
scorer.py - decides whether an AI model's answer is correct.

The model answers in free text (for example "The answer is Cardiology." or
"1,231 patients"), so we first extract the final answer, then compare it with
the reference answer that was calculated from the data.

Main function:
    score_answer(question, model_answer, item_names) -> True or False

  question     : one question dictionary from tasks.json
  model_answer : the text the AI model returned
  item_names   : the names of the items in the chart (list(task["data"].keys()))

Strict rules (to avoid giving marks by accident):
  - if the answer names several items when only one is asked for, it is wrong
  - if a hedge such as "increase or decrease" contains both options, it is wrong
  - for numbers, the LAST number in the text is treated as the final answer
"""

import re

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}

INCREASE_WORDS = {"increase", "increased", "increasing", "rise", "rose", "risen",
                  "rising", "grew", "growth", "up", "higher"}
DECREASE_WORDS = {"decrease", "decreased", "decreasing", "fall", "fell", "fallen",
                  "falling", "decline", "declined", "drop", "dropped", "down", "lower"}

NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def extract_number(text):
    """Return the last number in the text (digits or a number word), or None."""
    found = [(m.start(), float(m.group().replace(",", ""))) for m in NUMBER_RE.finditer(text)]
    for m in re.finditer(r"[a-z]+", text.lower()):
        if m.group() in NUMBER_WORDS:
            found.append((m.start(), float(NUMBER_WORDS[m.group()])))
    if not found:
        return None
    return sorted(found)[-1][1]


def find_names(text, item_names):
    """Return the item names mentioned in the text, in the order they appear.
    Names of 3 letters or fewer (May, Mon, ICU...) must match exactly in case,
    so that the ordinary word 'may' is not mistaken for the month 'May'."""
    hits = []
    for name in item_names:
        flags = 0 if len(name) <= 3 else re.IGNORECASE
        m = re.search(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", text, flags)
        if m:
            hits.append((m.start(), name))
    return [name for _, name in sorted(hits)]


def score_answer(question, model_answer, item_names):
    qtype = question["type"]
    ref = question["answer"]
    text = str(model_answer).strip()
    if not text:
        return False

    if qtype in ("count", "difference", "total"):
        got = extract_number(text)
        return got is not None and abs(got - float(ref)) < 1e-9

    if qtype in ("max", "min", "second_highest"):
        found = find_names(text, item_names)
        return len(found) == 1 and found[0] == ref

    if qtype == "above_average":
        return find_names(text, item_names) == list(ref)

    if qtype == "largest_rise":
        found = find_names(text, item_names)
        return found == ref.split(" to ")

    if qtype == "trend":
        words = set(re.findall(r"[a-z]+", text.lower()))
        says_up = bool(words & INCREASE_WORDS)
        says_down = bool(words & DECREASE_WORDS)
        if says_up == says_down:  # both or neither: not a clear answer
            return False
        return ("increase" if says_up else "decrease") == ref

    raise ValueError(f"Unknown question type: {qtype}")