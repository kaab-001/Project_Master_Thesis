import sys
from pathlib import Path
if not __debug__:
    raise SystemExit("Enable assertions")
base = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/"baseline"))
from checks import trial
from pathlib import Path
from datetime import datetime
import csv
import json
import platform
import shutil

repo = base.parents[1]

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

output = Path(
    base / "runs" / f"experiment_09_{timestamp}"
).resolve()

output.mkdir(parents=True, exist_ok=False)

shutil.copy2(__file__, output / "experiment_09.py")

rows = []

strategies = [
    ("original", False, False),
    ("overwrite", False, True),
    ("verified", True, False)
]

print("=" * 65)
print("EXPERIMENT 09 - IMAGE REVISION PRESERVATION")
print("Date:", datetime.now().isoformat())
print("Python:", platform.python_version())
print("System:", platform.platform())
print("=" * 65)

for case in ["replacement", "diagrams"]:

    print("\nTEST CASE:", case.upper())

    for strategy, checked, overwrite in strategies:

        folder = output / f"{case}_{strategy}"
        folder.mkdir()

        result = trial(
            repo,
            case,
            folder,
            checked,
            overwrite=overwrite
        )

        A = result["first_image"]
        B = result["new_task_image"]

        assert A != B

        labels = {A: "A", B: "B"}

        prediction = labels[result["prediction_input"]]
        first = labels[result["first_task_target_after_pass2"]]
        second = labels[result["second_task_target"]]

        result["prediction_revision"] = prediction
        result["first_task_revision"] = first
        result["second_task_revision"] = second

        result["all_conditions_satisfied"] = (
            prediction == "B"
            and first == "A"
            and second == "B"
        )

        print("\nStrategy:", strategy)
        print("Prediction input:", prediction)
        print("First task image:", first)
        print("Second task image:", second)
        print("Stored images:", result["staged_images"])
        print("All conditions satisfied:",
              result["all_conditions_satisfied"])

        (folder / "result.json").write_text(
            json.dumps(result, indent=4)
        )

        rows.append(result)

with (output / "results.csv").open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

assert len(rows) == 6

for row in rows:
    if row["variant"] == "verified":
        assert row["all_conditions_satisfied"]
        assert row["staged_images"] == 2

print("\n" + "=" * 65)
print("ALL SIX TRIALS COMPLETED")
print("Evidence saved:", output)
print("CSV saved:", output / "results.csv")
print("=" * 65)
