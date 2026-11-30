"""
Visual Task Factory - Chart Generator (Track 2)
Domain: MEDICAL / HOSPITAL (all data is synthetic, no real patients)

What this program does:
  1. Creates random hospital data (departments, months, medicines, wards, weekdays)
  2. Draws a chart image (bar, line or pie) as a PNG file
  3. Creates questions about each chart from templates
  4. Calculates the correct answers from the DATA (never from an AI model)
  5. Saves everything in tasks.json

Two difficulty levels:
  easy : the exact value is written on every bar / point / slice
  hard : no value labels. The values are spaced far enough apart that the
         answer can still be read from the picture alone (gridlines help),
         and only questions that can be answered visually are asked.

How to run:
  pip install -r requirements.txt
  python generate.py                  -> 50 tasks, saved in the output/ folder
  python generate.py --n 10 --seed 7  -> 10 tasks, using a different seed

Same seed = exactly the same output every time (repeatable for the judges).
"""

import argparse
import json
import os
import random

import matplotlib

matplotlib.use("Agg")  # lets us save images without opening a window
import matplotlib.pyplot as plt

# ---------------------------------------------------------------
# SCENARIOS: each scenario is one type of medical chart.
# "chart_types" lists which chart types make sense for that data.
# To add a new scenario, add one more dictionary to this list.
# ---------------------------------------------------------------
SCENARIOS = [
    {
        "id": "opd_departments",
        "title": "Outpatient Visits by Department (this month)",
        "x_label": "Department",
        "y_label": "Patients",
        "items": [
            "Cardiology", "Orthopedics", "Pediatrics", "Neurology", "Oncology",
            "Dermatology", "ENT", "Radiology", "Gynecology", "Urology",
        ],
        "ordered": False,       # show the items in random order
        "chart_types": ["bar", "pie"],
        "value_range": (40, 400),
        "entity": "department",
        "entity_pl": "departments",
        "measure": "number of outpatient visits",
        "diff_unit": "patients",
        "total_phrase": "outpatient visits",
        "summable": True,       # adding the values together makes sense
    },
    {
        "id": "monthly_admissions",
        "title": "Monthly Hospital Admissions",
        "x_label": "Month",
        "y_label": "Admissions",
        "items": [
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        ],
        "ordered": True,        # items always stay in their natural order
        "chart_types": ["bar", "line"],
        "value_range": (120, 600),
        "entity": "month",
        "entity_pl": "months",
        "measure": "number of admissions",
        "diff_unit": "admissions",
        "total_phrase": "admissions",
        "summable": True,
    },
    {
        "id": "pharmacy_stock",
        "title": "Pharmacy Stock Level by Medicine",
        "x_label": "Medicine",
        "y_label": "Units in stock",
        "items": [
            "Paracetamol", "Amoxicillin", "Insulin", "Metformin", "Aspirin",
            "Atorvastatin", "Omeprazole", "ORS",
        ],
        "ordered": False,
        "chart_types": ["bar", "pie"],
        "value_range": (50, 900),
        "entity": "medicine",
        "entity_pl": "medicines",
        "measure": "stock level",
        "diff_unit": "units",
        "total_phrase": "units in stock",
        "summable": True,
    },
    {
        "id": "ward_occupancy",
        "title": "Bed Occupancy by Ward (%)",
        "x_label": "Ward",
        "y_label": "Occupancy (%)",
        "items": [
            "ICU", "General", "Pediatric", "Maternity", "Surgical",
            "Cardiac", "Orthopedic", "Isolation",
        ],
        "ordered": False,
        "chart_types": ["bar"],  # a pie of percentages would be misleading
        "value_range": (30, 98),
        "entity": "ward",
        "entity_pl": "wards",
        "measure": "bed occupancy",
        "diff_unit": "percentage points",
        "total_phrase": "",
        "summable": False,      # a total of percentages is meaningless, so no "total" question
    },
    {
        "id": "weekday_emergency",
        "title": "Emergency Room Visits by Weekday",
        "x_label": "Weekday",
        "y_label": "Visits",
        "items": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "ordered": True,
        "chart_types": ["bar", "line", "pie"],
        "value_range": (20, 160),
        "entity": "weekday",
        "entity_pl": "weekdays",
        "measure": "number of emergency visits",
        "diff_unit": "visits",
        "total_phrase": "emergency visits",
        "summable": True,
    },
]

COLORS = ["#4C78A8", "#F58518", "#54A24B", "#E45756", "#72B7B2", "#B279A2"]
PIE_COLORS = [
    "#4C78A8", "#F58518", "#54A24B", "#E45756",
    "#72B7B2", "#B279A2", "#FF9DA6", "#9D755D",
]

HARD_GAP_FRACTION = 0.08   # in hard mode, values are at least 8% of the range apart
HARD_SHARE = 0.4           # about 40% of the tasks are hard


# ---------------------------------------------------------------
# Step 1: create random data
# ---------------------------------------------------------------
def make_data(rng):
    """Pick a scenario, a chart type and a difficulty, then create the data.
    Every item gets a different value (no ties)."""
    sc = rng.choice(SCENARIOS)
    chart_type = rng.choice(sc["chart_types"])
    difficulty = "hard" if rng.random() < HARD_SHARE else "easy"
    lo, hi = sc["value_range"]

    max_items = min(8, len(sc["items"]))
    if chart_type == "pie":
        max_items = min(6, max_items)  # too many slices are unreadable

    min_gap = 0
    if difficulty == "hard":
        # values come from a grid, so any two values differ by at least min_gap
        min_gap = max(int((hi - lo) * HARD_GAP_FRACTION), 1)
        grid = list(range(lo, hi + 1, min_gap))
        max_items = min(max_items, len(grid))
    n_items = rng.randint(3, max_items)

    if sc["ordered"]:
        # a consecutive run (for example Mar, Apr, May), kept in natural order
        start = rng.randint(0, len(sc["items"]) - n_items)
        names = sc["items"][start:start + n_items]
    else:
        names = rng.sample(sc["items"], n_items)

    if difficulty == "hard":
        values = rng.sample(grid, n_items)
        style = "hard"
    else:
        values = rng.sample(range(lo, hi + 1), n_items)  # distinct whole numbers
        # "close" style: sometimes make the top two values very near each other
        style = rng.choice(["normal", "normal", "close"])
        if style == "close":
            top = max(values)
            idx = rng.choice([i for i, v in enumerate(values) if v != top])
            gap = rng.randint(1, 3) if hi - lo > 100 else 1
            candidate = top - gap
            if candidate not in values and candidate >= lo:
                values[idx] = candidate

    return sc, chart_type, difficulty, min_gap, names, values, style


# ---------------------------------------------------------------
# Step 2: draw the chart image
# ---------------------------------------------------------------
def draw_chart(sc, chart_type, labels_shown, names, values, path, rng):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=100)
    color = rng.choice(COLORS)
    top = max(values)
    pad = max(top * 0.02, 1)

    if chart_type == "bar":
        bars = ax.bar(names, values, color=color)
        if labels_shown:
            for bar, v in zip(bars, values):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + pad,
                        str(v), ha="center", va="bottom", fontsize=11, fontweight="bold")
        ax.set_ylim(0, top * 1.15)

    elif chart_type == "line":
        xs = list(range(len(names)))
        ax.plot(xs, values, marker="o", linewidth=2, color=color)
        ax.set_xticks(xs)
        ax.set_xticklabels(names)
        if labels_shown:
            for x, v in zip(xs, values):
                ax.text(x, v + pad, str(v), ha="center", va="bottom",
                        fontsize=11, fontweight="bold")
        ax.set_ylim(0, top * 1.15)

    else:  # pie
        if labels_shown:
            labels = [f"{n}\n{v}" for n, v in zip(names, values)]
        else:
            labels = list(names)
        ax.pie(values, labels=labels, colors=PIE_COLORS[:len(values)],
               startangle=90, counterclock=False, labeldistance=1.15,
               wedgeprops={"edgecolor": "white"})
        ax.axis("equal")

    ax.set_title(sc["title"])
    if chart_type != "pie":
        ax.set_xlabel(sc["x_label"])
        ax.set_ylabel(sc["y_label"])
        plt.xticks(rotation=30 if len(names) > 5 else 0)
        if not labels_shown:
            ax.yaxis.grid(True, alpha=0.5)  # gridlines help to read hard charts
            ax.set_axisbelow(True)
    plt.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------
# Steps 3 and 4: questions (from templates) and answers (from the data)
# ---------------------------------------------------------------
def make_questions(sc, chart_type, difficulty, names, values, rng):
    data = dict(zip(names, values))
    ent, ent_pl = sc["entity"], sc["entity_pl"]
    ranked = sorted(data, key=data.get, reverse=True)  # highest first
    easy = difficulty == "easy"
    qs = []

    # Easy to read on every chart: counting
    qs.append(("count", f"How many {ent_pl} are shown in the chart?", len(names)))

    # Highest, lowest and second highest (values are all different, so one right answer)
    qs.append(("max", f"Which {ent} has the highest {sc['measure']}?", ranked[0]))
    qs.append(("min", f"Which {ent} has the lowest {sc['measure']}?", ranked[-1]))
    qs.append((
        "second_highest",
        f"Which {ent} has the second highest {sc['measure']}?",
        ranked[1],
    ))

    # Line chart questions (visual, so they are asked in both difficulty levels)
    if chart_type == "line":
        trend = "increase" if values[-1] > values[0] else "decrease"
        qs.append((
            "trend",
            f"Overall, did the {sc['measure']} increase or decrease from the first "
            f"{ent} ({names[0]}) to the last {ent} ({names[-1]})? "
            f"(answer 'increase' or 'decrease')",
            trend,
        ))
        steps = [values[i + 1] - values[i] for i in range(len(values) - 1)]
        best = max(steps)
        if best > 0 and steps.count(best) == 1:  # skip the question if it would be unclear
            i = steps.index(best)
            qs.append((
                "largest_rise",
                f"Between which two consecutive {ent_pl} is the largest increase? "
                f"(answer in the form 'A to B')",
                f"{names[i]} to {names[i + 1]}",
            ))

    # Questions that need exact numbers are only asked when the values are written on the chart
    if easy:
        a, b = rng.sample(names, 2)
        qs.append((
            "difference",
            f"By how many {sc['diff_unit']} do {a} and {b} differ? (give a positive number)",
            abs(data[a] - data[b]),
        ))
        if sc["summable"]:
            qs.append((
                "total",
                f"What is the total number of {sc['total_phrase']} across all {ent_pl} shown?",
                sum(values),
            ))
        avg = sum(values) / len(values)
        above = [n for n in names if data[n] > avg]
        qs.append((
            "above_average",
            f"Which {ent_pl} are above the average of all {ent_pl} shown? "
            f"(list them from left to right as shown in the chart)"
            if chart_type != "pie" else
            f"Which {ent_pl} are above the average of all {ent_pl} shown? "
            f"(list them in the order they appear clockwise from the top)",
            above,
        ))

    return [
        {"q_id": f"q{i + 1}", "type": t, "question": q, "answer": ans}
        for i, (t, q, ans) in enumerate(qs)
    ]


# ---------------------------------------------------------------
# Main
# ---------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=50, help="number of tasks to create")
    parser.add_argument("--seed", type=int, default=42, help="seed, so results are repeatable")
    parser.add_argument("--out", default="output", help="output folder")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    img_dir = os.path.join(args.out, "images")
    os.makedirs(img_dir, exist_ok=True)

    tasks = []
    for i in range(1, args.n + 1):
        sc, chart_type, difficulty, min_gap, names, values, style = make_data(rng)
        labels_shown = difficulty == "easy"
        task_id = f"task_{i:03d}"
        img_rel = f"images/{task_id}.png"
        draw_chart(sc, chart_type, labels_shown, names, values,
                   os.path.join(args.out, img_rel), rng)

        tasks.append({
            "task_id": task_id,
            "image": img_rel,
            "domain": "medical",
            "scenario": sc["id"],
            "chart_type": chart_type,
            "difficulty": difficulty,
            "labels_shown": labels_shown,
            "min_gap": min_gap,
            "variation_style": style,
            # ground truth: the image was drawn from exactly this data
            "data": dict(zip(names, values)),
            "questions": make_questions(sc, chart_type, difficulty, names, values, rng),
        })

    with open(os.path.join(args.out, "tasks.json"), "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)

    print(f"Done: {len(tasks)} tasks -> {args.out}/tasks.json")


if __name__ == "__main__":
    main()