from checks import trial
import checks
from pathlib import Path
from datetime import datetime
import platform
import csv
import json
import shutil
import hashlib
import tempfile

if not __debug__:
    raise SystemExit("Enable assertions")
base = Path(__file__).resolve().parents[1]
repo = base.parents[1]
with (base/'results/baseline/results.csv').open(newline='') as stream:
    reference = {row['case']: row for row in csv.DictReader(stream)}
parent = base / "runs"
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output = parent / f"rerun_01_08_{timestamp}"
output.mkdir(parents=True, exist_ok=False)

cases = [
    "unchanged",
    "renamed_copy",
    "tag_edit",
    "whitespace",
    "replacement",
    "no_xmp",
    "bad_xml",
    "empty_tags"
]

environment = {
    "date": datetime.now().isoformat(),
    "python": platform.python_version(),
    "system": platform.platform(),
    "expected_commit": checks.PIN,
    "method": "Offline controlled experiments"
}

(output / "environment.json").write_text(
    json.dumps(environment, indent=4)
)

for file in [
    "checks.py",
    "revision.py",
    "run_evidence.py"
]:
    shutil.copy2(base / "baseline" / file, output / file)

original_bind = checks.bind

def capture(m, d, root, *args):
    run, mt, dt, calls = original_bind(
        m, d, root, *args
    )

    def snapshot():
        run()

        name = (
            "pass2" if (root.parent / "pass1").exists()
            else "pass1"
        )

        destination = root.parent / name
        shutil.copytree(root, destination)

        records = {
            "metadata_tasks": mt,
            "detector_tasks": dt,
            "prediction_probe": calls
        }

        (destination / "task_records.json").write_text(
            json.dumps(records, indent=4, default=str)
        )

    return snapshot, mt, dt, calls

checks.bind = capture

rows = []

print("=" * 60)
print("DE4DS CONTROLLED EXPERIMENTS")
print("=" * 60)

for number, case in enumerate(cases, 1):

    folder = output / f"{number:02}_{case}"
    folder.mkdir()

    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        result = trial(repo, case, Path(tmp), False)

    (folder / "result.json").write_text(
        json.dumps(result, indent=4)
    )

    recorded = reference[case]
    differences = [
        key for key, value in result.items()
        if recorded.get(key) != str(value)
    ]

    result["previous_log"] = (
        "MATCH" if not differences else "REVIEW"
    )

    rows.append(result)

    print(
        f"{number:02} | {case:<15} | "
        f"{result['comparison']:<10} | "
        f"{result['previous_log']}"
    )

    if differences:
        print("Differences:", differences)

with (output / "results.csv").open("w", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=rows[0].keys()
    )
    writer.writeheader()
    writer.writerows(rows)

files = sorted(
    path for path in output.rglob("*")
    if path.is_file()
)

with (output / "SHA256SUMS.txt").open("w") as file:
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        file.write(f"{digest}  {path.relative_to(output)}\n")

print("=" * 60)
print("Experiments completed:", len(rows))
print("Evidence saved:", output)
print("CSV saved:", output / "results.csv")

if all(row["previous_log"] == "MATCH" for row in rows):
    print("ALL EIGHT PREVIOUS RESULTS REPRODUCED")
else:
    raise SystemExit("Some results require review.")
