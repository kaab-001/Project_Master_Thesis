from pathlib import Path
from datetime import datetime
import hashlib
import json
import csv
import time
import platform
import shutil
import torch
import ultralytics
import cv2
from ultralytics import YOLO

base = Path(__file__).resolve().parents[1]
image = base / "private/148.jpg"
weights = base.parents[1] / "yolo11n.pt"

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output = base / "runs" / f"experiment_11_{timestamp}"
output.mkdir(parents=True, exist_ok=False)

shutil.copy2(__file__, output / "experiment_11.py")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

image_hash = digest(image)
model_hash = digest(weights)

expected_image = "54c3a8026f2741dbf477247e0be198dc00d96a07090814059237ece772a8e466"
expected_model = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"

print("=" * 60)
print("EXPERIMENT 11 - YOLO11 OBJECT DETECTION")
print("=" * 60)
print("Date:", datetime.now().isoformat())
print("Python:", platform.python_version())
print("System:", platform.platform())
print("PyTorch:", torch.__version__)
print("Ultralytics:", ultralytics.__version__)
print("Image SHA256:", image_hash)
print("Model SHA256:", model_hash)

if image_hash != expected_image:
    raise SystemExit("Image checksum mismatch. Stop for review.")

if model_hash != expected_model:
    raise SystemExit("Model checksum mismatch. Stop for review.")

print("Image identity verified")
print("Official model identity verified")

print("\nLoading YOLO11n model...")

model = YOLO(str(weights))

print("Running CPU inference...")

start = time.perf_counter()

result = model.predict(
    source=str(image),
    conf=0.25,
    device="cpu",
    save=False,
    verbose=False
)[0]

elapsed = time.perf_counter() - start

height, width = result.orig_shape

print("\nImage width:", width)
print("Image height:", height)
print("Total detections:", len(result.boxes))
print("Prediction wall time (s):", round(elapsed, 4))
print("YOLO timing (ms):", result.speed)

detections = []

for number, box in enumerate(result.boxes, 1):

    class_id = int(box.cls.item())
    label = result.names[class_id]
    confidence = float(box.conf.item())

    x1, y1, x2, y2 = box.xyxy[0].tolist()
    cx, cy, bw, bh = box.xywhn[0].tolist()

    detection = {
        "id": number,
        "class_id": class_id,
        "label": label,
        "confidence": confidence,
        "x1": x1,
        "y1": y1,
        "x2": x2,
        "y2": y2,
        "center_x_normalized": cx,
        "center_y_normalized": cy,
        "width_normalized": bw,
        "height_normalized": bh,
        "ls_x_percent": x1 / width * 100,
        "ls_y_percent": y1 / height * 100,
        "ls_width_percent": (x2-x1) / width * 100,
        "ls_height_percent": (y2-y1) / height * 100
    }

    detections.append(detection)

    print(
        f"Detection {number}: {label} "
        f"| confidence = {confidence:.6f}"
    )

record = {
    "experiment": 11,
    "timestamp": timestamp,
    "image": image.name,
    "image_sha256": image_hash,
    "model": weights.name,
    "model_sha256": model_hash,
    "device": "cpu",
    "confidence_threshold": 0.25,
    "image_width": width,
    "image_height": height,
    "prediction_wall_seconds": elapsed,
    "timing_ms": result.speed,
    "detection_count": len(detections),
    "detections": detections
}

(output / "predictions.json").write_text(
    json.dumps(record, indent=4)
)

if detections:
    with (output / "detections.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=detections[0].keys()
        )
        writer.writeheader()
        writer.writerows(detections)

annotated = result.plot()

if not cv2.imwrite(str(output / "148_annotated.jpg"), annotated):
    raise RuntimeError("Could not save annotated image")

print("\n" + "=" * 60)
print("INFERENCE COMPLETED")
print("Results directory:", output.resolve())
print("=" * 60)
