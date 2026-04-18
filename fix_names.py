import json
from pathlib import Path

IN_FILE = Path("yolo11_base64_tasks.json")
OUT_FILE = Path("yolo11_base64_tasks_fixed.json")

with IN_FILE.open() as f:
    tasks = json.load(f)

for t in tasks:
    # Fix YOLO predictions (rectangle labels)
    for pred in t.get("predictions", []):
        for r in pred.get("result", []):
            if r.get("type") == "rectanglelabels":
                r["from_name"] = "bbox"
                r["to_name"] = "image"

OUT_FILE.write_text(json.dumps(tasks))
print("Wrote", OUT_FILE)
