from pathlib import Path
import xml.etree.ElementTree as ET
import json
import hashlib

IMAGES_DIR = Path("/home/kaab001/nikunj/state-aware-sync/images_for_test")

# Namespaces used in your XMP
NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "lr": "http://ns.adobe.com/lightroom/1.0/",
    "dc": "http://purl.org/dc/elements/1.1/",
    "tiff": "http://ns.adobe.com/tiff/1.0/",
    "exif": "http://ns.adobe.com/exif/1.0/",
}


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hash of the image file."""
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_description(root: ET.Element) -> str:
    """Extract caption/description from XMP if present."""
    el = root.find(".//dc:description//rdf:li", NS)
    if el is not None and el.text:
        return el.text.strip()

    el = root.find(".//tiff:ImageDescription//rdf:li", NS)
    if el is not None and el.text:
        return el.text.strip()

    el = root.find(".//exif:UserComment//rdf:li", NS)
    if el is not None and el.text:
        return el.text.strip()

    return ""


def extract_tags_and_description(xmp_path: Path):
    tree = ET.parse(xmp_path)
    root = tree.getroot()

    tags = []

    # 1) Lightroom hierarchicalSubject
    for bag in root.findall(".//lr:hierarchicalSubject/rdf:Bag", NS):
        for li in bag.findall("rdf:li", NS):
            if li.text:
                tags.append(li.text.replace("|", "/"))

    # 2) dc:subject keywords (flat)
    for bag in root.findall(".//dc:subject/rdf:Bag", NS):
        for li in bag.findall("rdf:li", NS):
            if li.text:
                tags.append(li.text.strip())

    # de-duplicate while preserving order
    seen = set()
    unique_tags = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique_tags.append(t)

    description = extract_description(root)
    return unique_tags, description


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)  # readable JSON [web:525]


def main():
    if not IMAGES_DIR.exists():
        raise SystemExit(f"IMAGES_DIR does not exist: {IMAGES_DIR}")

    # 1) Process images -> create .xmp.json
    image_exts = {".jpg", ".jpeg", ".png"}
    images = [p for p in IMAGES_DIR.iterdir() if p.is_file() and p.suffix.lower() in image_exts]

    print(f"Found {len(images)} images in {IMAGES_DIR}")

    for image_path in sorted(images, key=lambda p: p.name.lower()):
        xmp_path = image_path.with_suffix(image_path.suffix + ".xmp")
        sidecar_json = xmp_path.with_suffix(xmp_path.suffix + ".json")  # .jpg.xmp -> .jpg.xmp.json

        record = {
            "image": image_path.name,
            "xmp": xmp_path.name,
            "description": "No description available.",
            "tags": [],
            "sha256": None,
            "warnings": [],
        }

        if not xmp_path.exists():
            record["warnings"].append("missing_xmp")
            record["sha256"] = compute_sha256(image_path)
            write_json(sidecar_json, record)
            print(f"⚠️ Missing XMP for {image_path.name} -> wrote {sidecar_json.name} (with warnings)")
            continue

        try:
            tags, description = extract_tags_and_description(xmp_path)
            record["tags"] = tags
            if description.strip():
                record["description"] = description.strip()
        except Exception as e:
            record["warnings"].append(f"xmp_parse_error: {type(e).__name__}: {e}")

        record["sha256"] = compute_sha256(image_path)

        if not record["tags"]:
            record["warnings"].append("no_tags_extracted")

        write_json(sidecar_json, record)
        print(f"✅ Wrote {sidecar_json.name} (tags={len(record['tags'])})")

    # 2) Report orphan XMPs (optional visibility for your demo)
    xmps = [p for p in IMAGES_DIR.iterdir() if p.is_file() and p.name.lower().endswith((".jpg.xmp", ".jpeg.xmp", ".png.xmp"))]
    for xmp in sorted(xmps, key=lambda p: p.name.lower()):
        img = xmp.with_suffix("")  # removes the .xmp suffix -> gives ...jpg / ...png
        if not img.exists():
            print(f"ℹ️ Orphan XMP found (no image): {xmp.name}")


if __name__ == "__main__":
    main()
