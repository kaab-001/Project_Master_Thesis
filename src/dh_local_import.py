from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import requests

# -------------------------
# Config
# -------------------------
LS_BASE_URL = os.getenv("LS_BASE_URL", "http://141.26.157.209:8081").rstrip("/")
LS_PROJECT_ID = int(os.getenv("LS_PROJECT_ID", "13"))

# Direct API host + token (hard‑coded for now; you can move to env vars later)
LS_HOST = "http://127.0.0.1:8081"
LS_TOKEN = "d7236c71261a7d507a57abf4a5174d8cf890c6f3"

# Directory with test images + XMPs
IMAGES_DIR = Path(
    os.getenv("IMAGES_DIR", "/home/kaab001/nikunj/state-aware-sync/mnt_nextcloud")
)

# Optional public image host (not used in Base64 mode, but kept for future)
PUBLIC_IMAGE_HOST = os.getenv(
    "PUBLIC_IMAGE_HOST", "http://141.26.157.209:8009"
).rstrip("/")


# -------------------------
# Helpers
# -------------------------
def img_file_to_data_url(path: str) -> str:
    p = Path(path)
    ext = p.suffix.lower()
    if ext in [".jpg", ".jpeg"]:
        mime = "image/jpeg"
    elif ext == ".png":
        mime = "image/png"
    else:
        raise ValueError(f"Unsupported image type: {ext}")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def compute_sha256(image_path: Path) -> str:
    h = hashlib.sha256()
    with image_path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def read_metadata_for_image(image_path: Path) -> Optional[Dict[str, Any]]:
    """
    Read XMP sidecar next to the image.
    Requires:
      - a file IMAGES_DIR/<image_name>.xmp
      - at least one digiKam tag in <digiKam:TagsList>
    """
    xmp_path = IMAGES_DIR / f"{image_path.name}.xmp"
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

    # If no tags, treat as not relevant for this pipeline
    if not tags:
        return None

    return {
        "tags": tags,
        "description": description,
        "sha256": compute_sha256(image_path),
    }


def get_existing_hashes() -> Set[str]:
    """
    Fetch all tasks in the project and collect data.sha256 values.
    Used to skip already‑imported images.
    """
    url = f"{LS_BASE_URL}/api/tasks"
    headers = {"Authorization": f"Token {LS_TOKEN}"}

    seen: Set[str] = set()
    page = 1
    page_size = 100

    while True:
        r = requests.get(
            url,
            headers=headers,
            params={"project": LS_PROJECT_ID, "page": page, "page_size": page_size},
            timeout=30,
        )
        r.raise_for_status()
        payload = r.json()

        tasks: List[Dict[str, Any]] = []
        if isinstance(payload, dict):
            if isinstance(payload.get("tasks"), list):
                tasks = payload["tasks"]
            elif isinstance(payload.get("results"), list):
                tasks = payload["results"]

        if not tasks:
            break

        for t in tasks:
            h = ((t or {}).get("data") or {}).get("sha256")
            if h:
                seen.add(h)

        if isinstance(payload, dict) and "next" in payload:
            if not payload.get("next"):
                break
        else:
            if len(tasks) < page_size:
                break

        page += 1

    return seen


def import_tasks(tasks: List[Dict[str, Any]]) -> None:
    url = f"{LS_BASE_URL}/api/projects/{LS_PROJECT_ID}/import"
    headers = {"Authorization": f"Token {LS_TOKEN}", "Content-Type": "application/json"}

    batch_size = 100
    for i in range(0, len(tasks), batch_size):
        batch = tasks[i:i + batch_size]
        r = requests.post(url, headers=headers, json=batch, timeout=120)

        print(f"IMPORT batch {i//batch_size + 1} status:", r.status_code)
        if r.status_code >= 400:
            print("IMPORT response body:")
            print(r.text[:1000])
            r.raise_for_status()


def build_nested_taxonomy(tags: List[str]) -> List[Dict[str, Any]]:
    tree: Dict[str, Any] = {}
    for tag in tags:
        parts = tag.split("/")
        cur = tree
        for p in parts:
            cur = cur.setdefault(p, {})

    def to_list(d: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for k, v in d.items():
            out.append({"value": k, "children": to_list(v) if v else []})
        return out

    return to_list(tree)


def build_task(meta: Dict[str, Any], filename: str) -> Dict[str, Any]:
    """
    Build one Label Studio task:
      - image as Base64 data URL
      - filename, description, sha256
      - tagsNested and prefilled taxonomy annotation
    """
    tags = meta.get("tags", [])
    taxonomy_arr = [t.split("/") for t in tags]

    img_path = IMAGES_DIR / filename
    data_url = img_file_to_data_url(str(img_path))

    return {
        "data": {
            "image": data_url,
            "filename": filename,
            "description": meta.get("description", ""),
            "sha256": meta.get("sha256", ""),
            "tagsNested": build_nested_taxonomy(tags),
        },
        "annotations": [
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
        ],
    }


def main() -> None:
    exts = (".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG")
    images = [
        p for p in IMAGES_DIR.iterdir() if p.is_file() and p.suffix in exts
    ]

    print(f"Found {len(images)} image files in {IMAGES_DIR}")

    existing = get_existing_hashes()
    new_tasks: List[Dict[str, Any]] = []
    skipped = 0

    for image_path in sorted(images):
        meta = read_metadata_for_image(image_path)
        if not meta:
            print(f"Skipping {image_path.name}: no XMP or no tags")
            continue

        if meta["sha256"] in existing:
            skipped += 1
            print(f"Skipping {image_path.name}: sha256 already in Label Studio")
            continue

        task = build_task(meta, image_path.name)

        # Write individual .xmp.json for debugging
        individual_json = IMAGES_DIR / f"{image_path.name}.xmp.json"
        with individual_json.open("w", encoding="utf-8") as f:
            json.dump(task, f, indent=2, ensure_ascii=False)
        print(f"Wrote {individual_json.name}")

        new_tasks.append(task)

    print(f"Created {len(new_tasks)} tasks; skipped {skipped} existing")

    if new_tasks:
        print("Importing tasks to Label Studio...")
        import_tasks(new_tasks)
        time.sleep(1)
        print("Import complete")
    else:
        print("No new tasks to import")


if __name__ == "__main__":
    main()
