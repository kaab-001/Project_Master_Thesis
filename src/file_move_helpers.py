import os
import shutil

MERGED2_DIR = "/home/kaab001/nikunj/state-aware-sync/merged2"
ANNOT_READY_DIR = "/home/kaab001/nikunj/state-aware-sync/local_work/annot_ready"

IMAGE_EXTS = [".jpg", ".jpeg", ".png"]


def find_image_path(stem: str) -> str | None:
    """
    Given a stem like '992', return the full path to the first existing image
    in MERGED2_DIR with extensions from IMAGE_EXTS, or None if not found.
    """
    for ext in IMAGE_EXTS:
        candidate = os.path.join(MERGED2_DIR, f"{stem}{ext}")
        if os.path.exists(candidate):
            return candidate
    return None


def move_triplet_to_annot_ready(stem: str) -> str | None:
    """
    Copy image, .xmp and .xmp.json for a given stem from MERGED2_DIR into
    ANNOT_READY_DIR. Returns the full path to the copied image in ANNOT_READY_DIR,
    or None if no image was found.
    """
    os.makedirs(ANNOT_READY_DIR, exist_ok=True)

    # image
    src_image = find_image_path(stem)
    if src_image is None:
        return None

    image_name = os.path.basename(src_image)
    dst_image = os.path.join(ANNOT_READY_DIR, image_name)
    shutil.copy2(src_image, dst_image)

    # xmp
    src_xmp = os.path.join(MERGED2_DIR, f"{stem}.xmp")
    if os.path.exists(src_xmp):
        shutil.copy2(src_xmp, os.path.join(ANNOT_READY_DIR, os.path.basename(src_xmp)))

    # xmp.json
    src_xmp_json = os.path.join(MERGED2_DIR, f"{stem}.xmp.json")
    if os.path.exists(src_xmp_json):
        shutil.copy2(src_xmp_json, os.path.join(ANNOT_READY_DIR, os.path.basename(src_xmp_json)))

    return dst_image
