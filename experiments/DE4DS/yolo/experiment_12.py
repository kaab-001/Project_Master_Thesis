from pathlib import Path
from datetime import datetime
import hashlib
import json
import csv
import time
import platform
import shutil
import colorsys
import cv2
import torch
import ultralytics
from ultralytics import YOLO

base = Path(__file__).resolve().parents[1]
image = base / "private/148.jpg"
weights = base.parents[1] / "yolo11n.pt"

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

output = base / "runs" / f"experiment_12_{timestamp}"
output.mkdir(parents=True, exist_ok=False)

shutil.copy2(__file__, output / "experiment_12.py")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

expected_image = "54c3a8026f2741dbf477247e0be198dc00d96a07090814059237ece772a8e466"
expected_model = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"

if digest(image) != expected_image:
    raise SystemExit("Image checksum mismatch")

if digest(weights) != expected_model:
    raise SystemExit("Model checksum mismatch")

print("=" * 60)
print("EXPERIMENT 12 - INDIVIDUAL COLOUR DETECTION")
print("=" * 60)
print("Python:", platform.python_version())
print("PyTorch:", torch.__version__)
print("Ultralytics:", ultralytics.__version__)
print("Confidence threshold: 0.50")
print("Device: CPU")

model = YOLO(str(weights))

start = time.perf_counter()

result = model.predict(
    source=str(image),
    conf=0.25,
    device="cpu",
    save=False,
    verbose=False
)[0]

elapsed = time.perf_counter() - start

img = cv2.imread(str(image))
height, width = img.shape[:2]

threshold = 0.50

palette = [
    (255, 220, 0),     # Cyan
    (50, 230, 100),    # Green
    (0, 220, 255),     # Yellow
    (255, 80, 220),    # Purple
    (0, 140, 255),     # Orange
    (255, 100, 50),    # Blue
]

detections = []

print("\nOriginal detections:", len(result.boxes))

for box in result.boxes:

    confidence = float(box.conf.item())
    class_id = int(box.cls.item())
    label = result.names[class_id]

    if confidence < threshold:
        print(f"Excluded: {label} {confidence:.6f}")
        continue

    if label != "person":
        continue

    x1, y1, x2, y2 = box.xyxy[0].tolist()

    detections.append({
        "label": label,
        "confidence": confidence,
        "x1": x1,
        "y1": y1,
        "x2": x2,
        "y2": y2,
        "ls_x_percent": x1 / width * 100,
        "ls_y_percent": y1 / height * 100,
        "ls_width_percent": (x2-x1) / width * 100,
        "ls_height_percent": (y2-y1) / height * 100
    })

detections.sort(
    key=lambda d: d["confidence"],
    reverse=True
)

for i, detection in enumerate(detections):

    if i < len(palette):
        color = palette[i]
    else:
        rgb = colorsys.hsv_to_rgb(
            (i * 0.61803398875) % 1, 0.85, 1
        )
        color = tuple(int(c * 255) for c in rgb[::-1])

    detection["person_id"] = i + 1
    detection["color_bgr"] = color

    x1, y1, x2, y2 = [
        round(detection[k])
        for k in ("x1", "y1", "x2", "y2")
    ]

    cv2.rectangle(
        img, (x1, y1), (x2, y2), color, 3
    )

    print(
        f"Person {i+1}: "
        f"{detection['confidence']:.6f} "
        f"| BGR: {color}"
    )

# Draw individual confidence labels.

occupied = []

for detection in detections:

    color = detection["color_bgr"]
    confidence = detection["confidence"]

    x1 = round(detection["x1"])
    y1 = round(detection["y1"])
    x2 = round(detection["x2"])

    text = f"person {confidence:.2f}"

    font = cv2.FONT_HERSHEY_DUPLEX
    scale = 0.55
    thickness = 1

    (tw, th), baseline = cv2.getTextSize(
        text, font, scale, thickness
    )

    w = tw + 12
    h = th + baseline + 10

    candidates = [
        (x1, y1-h-3),
        (x2-w, y1-h-3),
        (x1-w-4, y1),
        (x2+4, y1),
        (x1, y1-2*h-6),
        (x1, y1-3*h-9)
    ]

    for tx, ty in candidates:

        tx = max(0, min(tx, width-w-1))
        ty = max(0, min(ty, height-h-1))

        overlap = any(
            tx < a+c and tx+w > a
            and ty < b+d and ty+h > b
            for a, b, c, d in occupied
        )

        if not overlap:
            break

    occupied.append((tx, ty, w, h))

    cv2.rectangle(
        img,
        (tx, ty),
        (tx+w, ty+h),
        color,
        -1
    )

    cv2.putText(
        img,
        text,
        (tx+6, ty+th+4),
        font,
        scale,
        (0, 0, 0),
        thickness,
        cv2.LINE_AA
    )

record = {
    "experiment": 12,
    "timestamp": timestamp,
    "image": image.name,
    "image_sha256": digest(image),
    "model": weights.name,
    "model_sha256": digest(weights),
    "python": platform.python_version(),
    "pytorch": torch.__version__,
    "ultralytics": ultralytics.__version__,
    "device": "cpu",
    "inference_threshold": 0.25,
    "display_threshold": threshold,
    "image_width": width,
    "image_height": height,
    "raw_detection_count": len(result.boxes),
    "retained_detection_count": len(detections),
    "prediction_wall_seconds": elapsed,
    "timing_ms": result.speed,
    "detections": detections
}

(output / "predictions_50.json").write_text(
    json.dumps(record, indent=4)
)

if detections:
    with (output / "detections_50.csv").open(
        "w", newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=detections[0].keys()
        )
        writer.writeheader()
        writer.writerows(detections)

if not cv2.imwrite(
    str(output / "148_multicolor.png"), img
):
    raise RuntimeError("Image saving failed")

print("\n" + "=" * 60)
print("Original detections:", len(result.boxes))
print("Retained persons:", len(detections))
print("Unique colours:", len(set(
    d["color_bgr"] for d in detections
)))
print("Prediction wall time:", round(elapsed, 4))
print("Results directory:", output.resolve())
print("EXPERIMENT 12 COMPLETED")
print("=" * 60)
