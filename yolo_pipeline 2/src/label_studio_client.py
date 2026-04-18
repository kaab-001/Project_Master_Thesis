import os
import requests

# Label Studio instance
LS_BASE_URL = "http://141.26.157.209:8081"

# YOLO Label Studio project ID
LS_PROJECT_ID = 15

# Your token (you can also move this to env var later)
LS_TOKEN = "d7236c71261a7d507a57abf4a5174d8cf890c6f3"


def build_task_from_local_image(path: str) -> dict:
    """
    Build a task that uses Label Studio local-files URLs:
    /data/local-files/?d=yolo_images/filename.jpg
    """
    filename = os.path.basename(path)

    # path is /home/.../state-aware-sync/yolo_images/filename
    # DOCUMENT_ROOT = /home/.../state-aware-sync
    # so relative is yolo_images/filename
    relative_path = f"yolo_images/{filename}"

    image_url = f"/data/local-files/?d={relative_path}"

    return {
        "data": {
            "image": image_url,
            "filename": filename,
            "description": "No Description Available.",
            "tagsNested": [],
        }
    }


def import_tasks(tasks: list[dict]) -> None:
    """
    Send a list of tasks to Label Studio /api/projects/<id>/import.
    """
    if not tasks:
        return

    url = f"{LS_BASE_URL}/api/projects/{LS_PROJECT_ID}/import"
    headers = {
        "Authorization": f"Token {LS_TOKEN}",
        "Content-Type": "application/json",
    }

    resp = requests.post(url, headers=headers, json=tasks, timeout=120)
    resp.raise_for_status()
