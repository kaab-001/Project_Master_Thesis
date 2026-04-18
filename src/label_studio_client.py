import os
from typing import Dict, List, Optional, Set

import requests

# Label Studio on the VM (same as in your browser)
LS_BASE_URL = "http://141.26.157.209:8081"
LS_TOKEN = "d7236c71261a7d507a57abf4a5174d8cf890c6f3"


def build_task_from_local_image(path: str, image_sha: str, xmp_sha: str, source_path: str) -> dict:
    """
    Build a basic task dict for an image in local_work/annot_ready,
    using Label Studio's /data/local-files endpoint on port 8081.
    """
    filename = os.path.basename(path)

    # Relative path under DOCUMENT_ROOT
    rel_path = f"local_work/annot_ready/{filename}"

    # Image URL served by Label Studio itself (same origin: 141.26.157.209:8081)
    image_url = f"{LS_BASE_URL}/data/local-files/?d={rel_path}"

    return {
        "data": {
            "image": image_url,      # used by <Image value="$image"/>
            "filename": filename,
            "sha256": image_sha,     # overridden in main.py with combined_sha
            "xmp_sha256": xmp_sha,   # overridden in main.py too
            "source_path": source_path,
            "description": "No Description Available.",
            "tagsNested": [],
        }
    }


def import_tasks(tasks: List[dict], project_id: int) -> None:
    if not tasks:
        return

    url = f"{LS_BASE_URL}/api/projects/{project_id}/import"
    headers = {
        "Authorization": f"Token {LS_TOKEN}",
        "Content-Type": "application/json",
    }
    resp = requests.post(url, headers=headers, json=tasks, timeout=120)
    resp.raise_for_status()


def get_existing_hashes(project_id: int) -> Set[str]:
    """
    Fetch all tasks in a project and collect data.sha256 values.
    Used for content-based deduplication (combined image+XMP hash).

    Returns an empty set on any error instead of None, so the caller
    can still proceed (at worst we lose the 'deleted in UI' detection
    for that run, but we won't crash).
    """
    hashes: Set[str] = set()
    page = 1
    page_size = 100

    while True:
        params: Dict[str, object] = {
            "project": project_id,
            "page": page,
            "page_size": page_size,
        }
        try:
            resp = requests.get(
                f"{LS_BASE_URL}/api/tasks",
                params=params,
                headers={"Authorization": f"Token {LS_TOKEN}"},
                timeout=60,
            )
        except Exception as e:
            print(f"get_existing_hashes: HTTP error for project {project_id}: {e}")
            return hashes  # empty set on error

        if resp.status_code != 200:
            print(
                f"get_existing_hashes: non-200 status {resp.status_code} "
                f"for project {project_id}: {resp.text[:200]}"
            )
            return hashes  # empty set on error

        payload = resp.json()
        tasks = payload.get("tasks")
        if not isinstance(tasks, list) or not tasks:
            break

        for t in tasks:
            if not isinstance(t, dict):
                continue
            d = t.get("data", {})
            if not isinstance(d, dict):
                continue
            h = d.get("sha256")
            if isinstance(h, str) and h:
                hashes.add(h)

        page += 1

    print(f"get_existing_hashes: collected {len(hashes)} hashes for project {project_id}")
    return hashes
