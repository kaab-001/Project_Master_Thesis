#!/usr/bin/env python3
import glob
import json
import os
import shutil
import hashlib
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

import requests
from ultralytics import YOLO

# ------------------ CONFIG ------------------

YOLO_STATE_PATH = Path("/home/kaab001/nikunj/state-aware-sync/yolo_state_merged2.json")
IMAGES_DIR = "/home/kaab001/nikunj/state-aware-sync/merged2"
YOLO_EXPORT_DIR = "/home/kaab001/nikunj/state-aware-sync/yolo_images"
YOLO_PREDS_DIR = "/home/kaab001/nikunj/state-aware-sync/yolo_preds"
YOLO_MODEL_PATH = "/home/kaab001/nikunj/state-aware-sync/yolo11n.pt"

LS_BASE_URL = "http://141.26.157.209:8081"
LS_PROJECT_ID = 22
LS_TOKEN = "d7236c71261a7d507a57abf4a5174d8cf890c6f3"

FROM_NAME_BBOX = "bbox"
FROM_NAME_TAXONOMY = "tags"   # must match <Taxonomy name="tags">
TO_NAME = "image"
ANNOTATOR_ID = 1

IMPORT_BATCH_SIZE = 25
PRED_BATCH_SIZE = 25
YOLO_BATCH_SIZE = 25

# ------------------ LOGGING ------------------

LOG_DIR = Path("/home/kaab001/nikunj/state-aware-sync/yolo_pipeline/yolo_logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)
MAIN_LOG_PATH = LOG_DIR / "main.log"


def log(msg: str) -> None:
    ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S +0000")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with MAIN_LOG_PATH.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ------------------ HASH / XMP HELPERS ------------------

def compute_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_xmp_sha256(image_path: str) -> str:
    """SHA256 of the .xmp sidecar file next to image, or '' if none."""
    xmp_path = Path(image_path).with_name(Path(image_path).name + ".xmp")
    if not xmp_path.exists():
        return ""
    return compute_sha256(str(xmp_path))


def combined_sha(image_sha: str, xmp_sha: str) -> str:
    return hashlib.sha256(f"{image_sha}|{xmp_sha}".encode("utf-8")).hexdigest()


def read_xmp_metadata(image_path: Path) -> Optional[Dict[str, Any]]:
    """
    Read XMP sidecar like de-dup:
    - tags: ['ICAn/Beobachtende', ...]
    - description: ACDSee notes if present
    """
    xmp_path = image_path.with_name(image_path.name + ".xmp")
    if not xmp_path.exists():
        return None

    try:
        root = ET.parse(str(xmp_path)).getroot()
    except Exception:
        return None

    ns = {
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "digiKam": "http://www.digikam.org/ns/1.0/",
        "acdsee": "http://ns.acdsee.com/iptc/1.0/",
    }

    tags: List[str] = []
    for tags_list in root.findall(".//digiKam:TagsList", ns):
        seq = tags_list.find("rdf:Seq", ns)
        if seq is not None:
            for li in seq.findall("rdf:li", ns):
                if li.text:
                    tags.append(li.text)

    description = ""
    for desc in root.findall(".//rdf:Description", ns):
        notes_attr = desc.attrib.get(f"{{{ns['acdsee']}}}notes")
        if notes_attr:
            description = notes_attr
            break

    if not tags:
        return None

    return {"tags": tags, "description": description}


def build_nested_taxonomy(tags: List[str]) -> List[Dict[str, Any]]:
    """Same as de-dup: 'ICAn/Beobachtende' → ICAn > Beobachtende tree."""
    tree: Dict[str, Any] = {}
    for tag in tags:
        parts = tag.split("/")
        cur = tree
        for p in parts:
            cur = cur.setdefault(p, {})

    def to_list(d: Dict[str, Any]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for k, v in d.items():
            out.append({"value": k, "children": to_list(v) if v else []})
        return out

    return to_list(tree)


def collect_all_tags_from_dataset() -> List[str]:
    """Union of all XMP digiKam tags across IMAGES_DIR."""
    all_files = find_image_files()
    all_tags: set = set()
    log(f"Collecting global tag set from {len(all_files)} images...")
    for path in all_files:
        meta = read_xmp_metadata(Path(path))
        if not meta:
            continue
        for t in meta.get("tags", []):
            all_tags.add(t)
    log(f"Global tag set size: {len(all_tags)} distinct tags")
    return sorted(all_tags)


GLOBAL_TAGS_NESTED: List[Dict[str, Any]] = []


# ------------------ BASIC FILE HELPERS ------------------

def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        log(f"WARNING: JSON decode failed for {path}, starting empty")
        return {}


def save_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w") as f:
        json.dump(data, f, indent=2)
    tmp.replace(path)


def find_image_files() -> List[str]:
    patterns = [
        os.path.join(IMAGES_DIR, "*.jpg"),
        os.path.join(IMAGES_DIR, "*.jpeg"),
        os.path.join(IMAGES_DIR, "*.png"),
        os.path.join(IMAGES_DIR, "*.JPG"),
        os.path.join(IMAGES_DIR, "*.JPEG"),
        os.path.join(IMAGES_DIR, "*.PNG"),
    ]
    files: List[str] = []
    for pat in patterns:
        files.extend(glob.glob(pat))
    files.sort()
    return files


# ------------------ LABEL STUDIO HELPERS ------------------

def get_tasks_by_filename() -> Dict[str, Dict[str, Any]]:
    """
    Fetch all tasks in LS project, keyed by filename.
    Used to detect:
      - existing tasks with same combined_sha (skip)
      - tasks deleted in UI (state has filename, LS doesn't)
    """
    url = f"{LS_BASE_URL}/api/tasks"
    headers = {"Authorization": f"Token {LS_TOKEN}"}
    mapping: Dict[str, Dict[str, Any]] = {}
    page, page_size = 1, 100

    while True:
        resp = requests.get(
            url,
            headers=headers,
            params={"project": LS_PROJECT_ID, "page": page, "page_size": page_size},
            timeout=60,
        )
        if resp.status_code == 404 or resp.status_code >= 500:
            log(f"WARNING: /api/tasks page {page} returned {resp.status_code}, stopping.")
            break

        resp.raise_for_status()
        data = resp.json()
        tasks = (
            data if isinstance(data, list)
            else data.get("tasks") or data.get("results") or data.get("items") or []
        )
        if not tasks:
            break

        for t in tasks:
            d = t.get("data") or {}
            fn = d.get("filename")
            if fn:
                mapping[fn] = {
                    "id": t["id"],
                    "sha256": d.get("sha256"),        # we store combined_sha here
                    "xmp_sha256": d.get("xmp_sha256"),
                }

        if len(tasks) < page_size:
            break
        page += 1

    log(f"get_tasks_by_filename: {len(mapping)} entries from LS project {LS_PROJECT_ID}")
    return mapping


def build_task_payload(
    filename: str,
    image_sha: str,
    xmp_sha: str,
    comb_sha: str,
    description: str,
    yolo_labels: List[str],
    detections: List[Dict[str, Any]],
    xmp_tags: List[str],
) -> Dict[str, Any]:
    """
    Build LS task:
      - data: image URL, description, tagsNested=GLOBAL_TAGS_NESTED, sha256=combined_sha
      - annotations: taxonomy (from XMP) + YOLO rectanglelabels
    """
    rel = f"yolo_images/{filename}"
    image_url = f"/data/local-files/?d={rel}"
    desc = description if description else "No Description Available."
    unique_yolo = sorted(set(yolo_labels))
    auto_summary = ("Detected: " + ", ".join(unique_yolo)) if unique_yolo else "Detected: (no objects)"

    data = {
        "image":        image_url,
        "filename":     filename,
        "description":  desc,
        "tagsNested":   GLOBAL_TAGS_NESTED,
        "sha256":       comb_sha,     # combined_sha for dedup
        "image_sha256": image_sha,
        "xmp_sha256":   xmp_sha,
        "auto_summary": auto_summary,
    }

    result: List[Dict[str, Any]] = []

    if xmp_tags:
        taxonomy_arr = [t.split("/") for t in xmp_tags]
        result.append({
            "from_name": FROM_NAME_TAXONOMY,
            "to_name":   TO_NAME,
            "type":      "taxonomy",
            "value":     {"taxonomy": taxonomy_arr},
        })

    for idx, det in enumerate(detections):
        label = det["label"]
        x_c, y_c, w, h = det["bbox_xywhn"]
        result.append({
            "id":        f"yolo-{idx}",
            "from_name": FROM_NAME_BBOX,
            "to_name":   TO_NAME,
            "type":      "rectanglelabels",
            "value": {
                "x":               (x_c - w / 2.0) * 100.0,
                "y":               (y_c - h / 2.0) * 100.0,
                "width":           w * 100.0,
                "height":          h * 100.0,
                "rotation":        0,
                "rectanglelabels": [label],
            },
        })

    annotation = {
        "result":        result,
        "ground_truth":  False,
        "was_cancelled": False,
        "lead_time":     0,
        "completed_by":  ANNOTATOR_ID,
    }

    return {"data": data, "annotations": [annotation]}


def build_prediction(detections: List[Dict[str, Any]]) -> Dict[str, Any]:
    results = []
    for idx, det in enumerate(detections):
        label = det["label"]
        x_c, y_c, w, h = det["bbox_xywhn"]
        results.append({
            "id":        f"yolo-{idx}",
            "from_name": FROM_NAME_BBOX,
            "to_name":   TO_NAME,
            "type":      "rectanglelabels",
            "value": {
                "x":               (x_c - w / 2.0) * 100.0,
                "y":               (y_c - h / 2.0) * 100.0,
                "width":           w * 100.0,
                "height":          h * 100.0,
                "rotation":        0,
                "rectanglelabels": [label],
            },
        })
    score = max((d.get("confidence", 0.0) for d in detections), default=0.0)
    return {"model_version": "yolo11n", "score": score, "result": results}


def import_tasks_to_ls(tasks: List[Dict[str, Any]]) -> None:
    url = f"{LS_BASE_URL}/api/projects/{LS_PROJECT_ID}/import"
    headers = {"Authorization": f"Token {LS_TOKEN}", "Content-Type": "application/json"}
    resp = requests.post(url, headers=headers, json=tasks, timeout=120)
    resp.raise_for_status()


def import_tasks_in_batches(tasks: List[Dict[str, Any]]) -> None:
    for i in range(0, len(tasks), IMPORT_BATCH_SIZE):
        chunk = tasks[i:i + IMPORT_BATCH_SIZE]
        log(f"  Importing batch {i // IMPORT_BATCH_SIZE + 1} with {len(chunk)} tasks...")
        import_tasks_to_ls(chunk)


def push_predictions(filenames: List[str], filename_to_info: Dict[str, Dict[str, Any]]) -> None:
    url = f"{LS_BASE_URL}/api/predictions"
    headers = {"Authorization": f"Token {LS_TOKEN}", "Content-Type": "application/json"}
    pushed = 0
    for filename in filenames:
        sidecar_path = Path(YOLO_PREDS_DIR) / f"{filename}.yolo.json"
        if not sidecar_path.exists():
            continue
        info = filename_to_info.get(filename)
        if not info:
            continue
        with sidecar_path.open("r") as f:
            sidecar = json.load(f)
        detections = sidecar.get("detections", [])
        if not detections:
            continue
        pred = build_prediction(detections)
        pred["task"] = info["id"]
        resp = requests.post(url, headers=headers, json=pred, timeout=120)
        if resp.status_code in (200, 201):
            pushed += 1
        else:
            log(f"  WARNING: prediction POST failed for {filename}: {resp.status_code}")
    log(f"  Pushed {pushed} predictions")


# ------------------ YOLO PIPELINE WITH ROBUST DE-DUP ------------------

def run_yolo_on_new_images(limit: Optional[int] = None) -> None:
    os.makedirs(YOLO_EXPORT_DIR, exist_ok=True)
    os.makedirs(YOLO_PREDS_DIR, exist_ok=True)

    state: Dict[str, Any] = load_json(YOLO_STATE_PATH)

    all_files = find_image_files()
    if not all_files:
        log(f"No images found in {IMAGES_DIR}")
        return
    if limit is not None:
        all_files = all_files[:limit]

    total_scanned = len(all_files)
    log(f"Found {total_scanned} image files in {IMAGES_DIR}")

    existing_tasks = get_tasks_by_filename()

    # Build map: combined_sha -> filename(s) from state for fast content-dedup
    combined_to_name: Dict[str, str] = {}
    for name, info in state.items():
        if isinstance(info, dict) and info.get("combined_sha"):
            combined_to_name[info["combined_sha"]] = name

    model = YOLO(YOLO_MODEL_PATH)

    # Stats counters
    imported = 0
    skipped_content_dupes = 0
    skipped_up_to_date = 0
    reimport_deleted = 0
    reimport_changed = 0
    skipped_no_xmp = 0

    for batch_start in range(0, len(all_files), YOLO_BATCH_SIZE):
        batch_files = all_files[batch_start:batch_start + YOLO_BATCH_SIZE]
        log(f"=== Batch {batch_start // YOLO_BATCH_SIZE + 1}: "
            f"files {batch_start}–{batch_start + len(batch_files) - 1} ===")

        tasks_to_import: List[Dict[str, Any]] = []
        imported_filenames: List[str] = []

        for src_path in batch_files:
            filename = os.path.basename(src_path)
            image_path = Path(src_path)

            image_sha = compute_sha256(src_path)
            xmp_sha = compute_xmp_sha256(src_path)
            comb_sha = combined_sha(image_sha, xmp_sha)

            prev_info = state.get(filename)
            prev_comb = prev_info.get("combined_sha") if isinstance(prev_info, dict) else None

            # 1) Content-based dedup, like SHA256 test:
            other = combined_to_name.get(comb_sha)
            if other and other != filename:
                log(f"  SKIP content-duplicate: {filename} (same combined_sha as {other})")
                state[filename] = {
                    "combined_sha": comb_sha,
                    "image_sha": image_sha,
                    "xmp_sha": xmp_sha,
                }
                skipped_content_dupes += 1
                continue

            # 2) LS-side dedup: same combined_sha already in LS for this filename
            ls_info = existing_tasks.get(filename)
            ls_comb_sha = ls_info.get("sha256") if ls_info else None
            if ls_comb_sha == comb_sha:
                log(f"  SKIP up-to-date in LS: {filename}")
                state[filename] = {
                    "combined_sha": comb_sha,
                    "image_sha": image_sha,
                    "xmp_sha": xmp_sha,
                }
                skipped_up_to_date += 1
                combined_to_name[comb_sha] = filename
                continue

            # Decide reason (new / deleted / changed)
            if prev_comb == comb_sha and ls_info is None:
                reason = "same combined_sha as state but missing in LS; re-importing task"
                reimport_deleted += 1
            elif prev_comb is None:
                reason = "new file (not in state); importing"
            elif prev_comb != comb_sha:
                reason = (
                    f"image/XMP changed (state={prev_comb[:8]}..., "
                    f"new={comb_sha[:8]}...); importing updated task"
                )
                reimport_changed += 1
            else:
                reason = "hash mismatch; importing"
                reimport_changed += 1

            log(f"  {filename}: {reason}")

            # Copy image into yolo_images
            dst_path = os.path.join(YOLO_EXPORT_DIR, filename)
            if not os.path.exists(dst_path):
                shutil.copy2(src_path, dst_path)

            # XMP metadata
            meta = read_xmp_metadata(image_path)
            xmp_tags: List[str] = []
            description = ""
            if meta:
                xmp_tags = meta.get("tags", [])
                description = meta.get("description", "")
                log(f"    XMP: {len(xmp_tags)} tags")
            else:
                log(f"    No XMP sidecar or no tags for {filename}")
                skipped_no_xmp += 1

            # Run YOLO
            results = model.predict(source=dst_path, conf=0.25, save=False, verbose=False)
            detections: List[Dict[str, Any]] = []
            yolo_labels: List[str] = []

            if results:
                res = results[0]
                names = res.names
                unique_det: Dict[tuple, Dict[str, Any]] = {}
                for box in res.boxes:
                    xywh = box.xywhn[0].tolist()
                    cls_idx = int(box.cls[0].item())
                    score = float(box.conf[0].item())
                    label = names.get(cls_idx, str(cls_idx))
                    key = (label, round(xywh[0], 4), round(xywh[1], 4),
                           round(xywh[2], 4), round(xywh[3], 4))
                    det = {"label": label, "confidence": score, "bbox_xywhn": xywh}
                    if key not in unique_det or score > unique_det[key]["confidence"]:
                        unique_det[key] = det

                detections = list(unique_det.values())
                yolo_labels = [d["label"] for d in detections]

                sidecar_path = Path(YOLO_PREDS_DIR) / f"{filename}.yolo.json"
                with sidecar_path.open("w") as f:
                    json.dump({"image": filename, "detections": detections}, f, indent=2)
                log(f"    YOLO: {len(detections)} detections")

            # Build LS task
            task = build_task_payload(
                filename=filename,
                image_sha=image_sha,
                xmp_sha=xmp_sha,
                comb_sha=comb_sha,
                description=description,
                yolo_labels=yolo_labels,
                detections=detections,
                xmp_tags=xmp_tags,
            )
            tasks_to_import.append(task)
            imported_filenames.append(filename)

            # Update state maps
            state[filename] = {
                "combined_sha": comb_sha,
                "image_sha": image_sha,
                "xmp_sha": xmp_sha,
            }
            combined_to_name[comb_sha] = filename

        # Import and push predictions for this batch
        if tasks_to_import:
            log(f"Importing {len(tasks_to_import)} tasks into LS...")
            import_tasks_in_batches(tasks_to_import)
            imported += len(tasks_to_import)

            # refresh LS tasks map and push predictions
            existing_tasks = get_tasks_by_filename()
            push_predictions(imported_filenames, existing_tasks)
        else:
            log("No tasks to import for this batch.")

        save_json(YOLO_STATE_PATH, state)

    # Final stats
    log("=" * 60)
    log("YOLO PIPELINE STATS")
    log(f"  Total images scanned     : {total_scanned}")
    log(f"  Imported (new/updated)   : {imported}")
    log(f"  Re-imported (deleted UI) : {reimport_deleted}")
    log(f"  Re-imported (changed)    : {reimport_changed}")
    log(f"  Skipped content dupes    : {skipped_content_dupes}")
    log(f"  Skipped up-to-date in LS : {skipped_up_to_date}")
    log(f"  Skipped (no/invalid XMP) : {skipped_no_xmp}")
    log("=" * 60)


if __name__ == "__main__":
    # Build global taxonomy once, like de-dup
    all_tags = collect_all_tags_from_dataset()
    GLOBAL_TAGS_NESTED = build_nested_taxonomy(all_tags)
    log(f"GLOBAL_TAGS_NESTED built with {len(GLOBAL_TAGS_NESTED)} top-level nodes")

    run_yolo_on_new_images(limit=None)
