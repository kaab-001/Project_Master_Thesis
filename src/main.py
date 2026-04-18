import glob
import json
import os
import hashlib
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List
from datetime import datetime
import sys
import logging

from .label_studio_client import (
    build_task_from_local_image,
    import_tasks,
    get_existing_hashes,
)

# Logging to stdout + logs/main.log
LOG_DIR = Path("/home/kaab001/nikunj/state-aware-sync/logs")
LOG_FILE = LOG_DIR / "main.log"

MERGED2_PATH = "/home/kaab001/nikunj/state-aware-sync/merged2"


def check_merged2_mounted(path: str = MERGED2_PATH) -> None:
    """
    Exit the program if merged2 is not a healthy, mounted directory.
    """
    if not os.path.isdir(path):
        logging.error("merged2 check failed: %s is not a directory or does not exist", path)
        sys.exit(1)

    try:
        _ = os.listdir(path)
    except OSError as e:
        logging.error("merged2 check failed: cannot listdir(%s): %s", path, e)
        sys.exit(1)

    logging.info("merged2 check OK: %s is mounted and readable", path)


def log(msg: str) -> None:
    now = datetime.now().astimezone()
    ts = now.strftime("%Y-%m-%d %H:%M:%S %z")
    line = f"[{ts}] {msg}\n"

    sys.stdout.write(line)
    sys.stdout.flush()

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line)


# Source images (Nextcloud mount, read-only)
IMAGES_DIR = "/home/kaab001/nikunj/state-aware-sync/merged2"

# Local working area for Label Studio (normal disk, inside repo)
LOCAL_WORK_ROOT = "/home/kaab001/nikunj/state-aware-sync/local_work"
ANNOT_READY_DIR = os.path.join(LOCAL_WORK_ROOT, "annot_ready")

# Local state file (per filename)
STATE_PATH = Path("/home/kaab001/nikunj/state-aware-sync/state_merged2.json")

IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"]


def compute_sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {}
    with STATE_PATH.open("r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}


def save_state(state: dict) -> None:
    with STATE_PATH.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def find_image_files() -> List[str]:
    patterns = [os.path.join(IMAGES_DIR, f"*{ext}") for ext in IMAGE_EXTS]
    files: List[str] = []
    for pat in patterns:
        files.extend(glob.glob(pat))
    files.sort()
    return files


def read_xmp_metadata(image_path: Path) -> Dict[str, Any] | None:
    """
    Read XMP sidecar next to the image and extract:
    - flat digiKam tags
    - ACDSee notes as description
    - image_sha (SHA256 of the image file)
    """
    xmp_path = image_path.with_name(image_path.name + ".xmp")
    if not xmp_path.exists():
        return None

    try:
        root = ET.parse(xmp_path).getroot()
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
    image_sha = compute_sha256_file(str(image_path))

    return {
        "tags": tags,
        "description": description,
        "image_sha": image_sha,
    }


def build_nested_taxonomy(tags: List[str]) -> List[Dict[str, Any]]:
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
    """
    Scan all images under IMAGES_DIR and collect the union
    of all digiKam tag strings present in their XMP files.
    """
    all_files = find_image_files()
    all_tags = set()

    log(f"Collecting global tag set from {len(all_files)} images...")

    for path in all_files:
        image_path = Path(path)
        xmp_path = image_path.with_name(image_path.name + ".xmp")
        if not xmp_path.exists():
            continue

        meta = read_xmp_metadata(image_path)
        if not meta:
            continue

        for t in meta.get("tags", []):
            all_tags.add(t)

    log(f"Global tag set size: {len(all_tags)} distinct tags")
    return sorted(all_tags)


# Built once at startup
GLOBAL_TAGS_NESTED: List[Dict[str, Any]] = []


def copy_triplet_to_annot_ready(image_path: Path) -> Path:
    """
    Copy image, .xmp and .xmp.json from merged2 into local_work/annot_ready.
    Returns the path to the copied image in annot_ready.
    """
    os.makedirs(ANNOT_READY_DIR, exist_ok=True)

    filename = image_path.name

    dst_image_path = Path(ANNOT_READY_DIR) / filename
    shutil.copy2(str(image_path), str(dst_image_path))

    xmp_src = image_path.with_name(filename + ".xmp")
    if xmp_src.exists():
        shutil.copy2(str(xmp_src), str(Path(ANNOT_READY_DIR) / xmp_src.name))

    xmp_json_src = image_path.with_name(filename + ".xmp.json")
    if xmp_json_src.exists():
        shutil.copy2(str(xmp_json_src), str(Path(ANNOT_READY_DIR) / xmp_json_src.name))

    return dst_image_path


def build_task_with_xmp(local_image_path: Path, meta: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build one Label Studio task using the LOCAL (annot_ready) image path:
    - image as URL (from build_task_from_local_image)
    - filename, description, combined_sha, image_sha/xmp_sha, source_path
    - tagsNested (GLOBAL taxonomy) and prefilled taxonomy annotation
    """
    image_sha = meta.get("image_sha", "")
    xmp_sha = meta.get("xmp_sha", "")
    combined_sha = meta.get("combined_sha", "")
    source_path = meta.get("source_path", "")

    base_task = build_task_from_local_image(
        str(local_image_path),
        image_sha=image_sha,
        xmp_sha=xmp_sha,
        source_path=source_path,
    )

    if not isinstance(base_task, dict) or "data" not in base_task:
        raise ValueError("build_task_from_local_image must return a dict with 'data'")

    tags = meta.get("tags", [])
    taxonomy_arr = [t.split("/") for t in tags]

    data = base_task["data"]
    filename = local_image_path.name

    data["filename"] = filename
    data["description"] = meta.get("description", "")
    data["sha256"] = combined_sha
    data["image_sha256"] = image_sha
    data["xmp_sha256"] = xmp_sha
    data["source_path"] = source_path
    data["tagsNested"] = GLOBAL_TAGS_NESTED

    annotations = [
        {
            "result": [
                {
                    "from_name": "tags",
                    "to_name": "image",
                    "type": "taxonomy",
                    "value": {"taxonomy": taxonomy_arr},
                }
            ]
        }
    ]

    base_task["annotations"] = annotations
    return base_task


def run_once() -> None:
    log("run_once started (n=30, SHA-based, LS-aware, URL pipeline)")

    PROJECT_ID = 21

    state = load_state()
    existing = get_existing_hashes(PROJECT_ID)

    if existing is None and state:
        log(
            "Failed to fetch existing sha256 hashes from LS and local state is not empty. "
            "Aborting run to avoid duplicates."
        )
        return

    existing_hashes = set(existing or [])

    all_files = find_image_files()
    log(f"Found {len(all_files)} image files in {IMAGES_DIR}")

    if not all_files:
        log(f"No images found in {IMAGES_DIR}")
        return

    new_tasks: List[Dict[str, Any]] = []
    imported_count = 0
    skipped_duplicates = 0

    for path in all_files:
        image_path = Path(path)
        filename = image_path.name
        xmp_path = image_path.with_name(image_path.name + ".xmp")

        if not xmp_path.exists():
            log(f"Skipping {filename} (no XMP yet: {xmp_path.name})")
            continue

        meta = read_xmp_metadata(image_path)
        if not meta:
            log(f"Skipping {filename} (no tags or invalid XMP)")
            continue

        image_sha = meta["image_sha"]
        xmp_sha = compute_sha256_file(str(xmp_path))

        combined_raw = f"{image_sha}|{xmp_sha}"
        combined_sha = hashlib.sha256(combined_raw.encode("utf-8")).hexdigest()

        prev = state.get(filename)
        prev_sha = prev.get("combined_sha") if isinstance(prev, dict) else None

        duplicates_by_hash = [
            name
            for name, info in state.items()
            if (
                isinstance(info, dict)
                and info.get("combined_sha") == combined_sha
                and name != filename
            )
        ]
        if duplicates_by_hash:
            log(
                f"Skipping {filename} (duplicate content, same combined_sha as "
                f"{duplicates_by_hash[0]})"
            )
            state[filename] = {
                "combined_sha": combined_sha,
                "image_sha": image_sha,
                "xmp_sha": xmp_sha,
                "source_path": str(image_path),
            }
            skipped_duplicates += 1
            continue

        if combined_sha in existing_hashes:
            log(f"Skipping {filename} (already present in LS with same image+XMP)")
            state[filename] = {
                "combined_sha": combined_sha,
                "image_sha": image_sha,
                "xmp_sha": xmp_sha,
                "source_path": str(image_path),
            }
            continue

        if prev_sha == combined_sha:
            log(
                f"{filename}: same combined_sha as local state but missing in LS; "
                "re-importing task."
            )
        elif prev_sha is None:
            log(f"{filename}: new file (not in state); importing.")
        else:
            log(
                f"{filename}: image/XMP changed "
                f"(state_sha={prev_sha[:8]}..., new_sha={combined_sha[:8]}...); "
                "importing updated task."
            )

        local_image_path = copy_triplet_to_annot_ready(image_path)

        task = build_task_with_xmp(
            local_image_path,
            {
                **meta,
                "xmp_sha": xmp_sha,
                "combined_sha": combined_sha,
                "source_path": str(image_path),
            },
        )

        new_tasks.append(task)
        imported_count += 1

        json_path = Path(ANNOT_READY_DIR) / f"{image_path.name}.xmp.json"
        try:
            json_path.parent.mkdir(parents=True, exist_ok=True)
            with json_path.open("w", encoding="utf-8") as f:
                json.dump(task, f, indent=2, ensure_ascii=False)
            log(f"Wrote {json_path}")
        except Exception as e:
            log(f"Failed to write {json_path}: {e}")

        state[filename] = {
            "combined_sha": combined_sha,
            "image_sha": image_sha,
            "xmp_sha": xmp_sha,
            "source_path": str(image_path),
        }

    if not new_tasks:
        log("No new or changed image+XMP combinations to upload. Skipping import.")
        save_state(state)
        return

    output_json = os.path.join(ANNOT_READY_DIR, "dedup_tasks_merged2_urls.json")
    os.makedirs(ANNOT_READY_DIR, exist_ok=True)
    try:
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(new_tasks, f, indent=2, ensure_ascii=False)
        log(f"Wrote {len(new_tasks)} tasks to {output_json}")
    except Exception as e:
        log(f"Failed to write JSON to {output_json}: {e}")

    total = len(new_tasks)
    batch_size = 100
    start = 0
    while start < total:
        batch = new_tasks[start : start + batch_size]
        end = start + len(batch) - 1
        log(
            f"Uploading batch {start // batch_size + 1}: tasks {start}–{end} "
            f"(total {total}) to Label Studio (project {PROJECT_ID})..."
        )
        import_tasks(batch, project_id=PROJECT_ID)
        start += batch_size

    save_state(state)
    log(
        f"Stats: files_scanned={len(all_files)}, "
        f"imported={imported_count}, "
        f"skipped_duplicates={skipped_duplicates}"
    )
    log("Import finished (n=30, SHA-based, LS-aware, URL pipeline).")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    check_merged2_mounted()

    all_tags = collect_all_tags_from_dataset()
    GLOBAL_TAGS_NESTED = build_nested_taxonomy(all_tags)

    print(">>> __main__ entry in src.main")
    run_once()
