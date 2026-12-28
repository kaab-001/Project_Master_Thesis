"""Small, testable functions for the manuscript listings. Python 3.11+."""
from hashlib import file_digest, sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory


def revision(image, xmp):
    photo = sha256(image).hexdigest()
    xml = "" if xmp is None else sha256(xmp).hexdigest()
    pair = f"{photo}|{xml}".encode("utf-8")
    return photo, xml, sha256(pair).hexdigest()


def verify(path, expected):
    with path.open("rb") as f:
        actual = file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise ValueError("Image revision mismatch")


def stage(src, root, expected):
    dst = root / (expected + src.suffix.lower())
    if not dst.exists():
        with TemporaryDirectory(dir=root) as d:
            tmp = Path(d) / dst.name
            copyfile(src, tmp)
            verify(tmp, expected)
            tmp.replace(dst)
    verify(dst, expected)
    return dst


def rectangle(xc, yc, w, h):
    """Normalised centre and size to unrotated Label Studio percentages."""
    return 100 * (xc - w / 2), 100 * (yc - h / 2), 100 * w, 100 * h
