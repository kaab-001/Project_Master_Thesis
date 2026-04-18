import os


class NextcloudClient:
    def __init__(self, base_dir: str):
        # Local path on the VM where merged2 is mounted
        self.base_dir = base_dir

    def list_images(self):
        exts = {".jpg", ".jpeg", ".png"}
        files = []
        for name in sorted(os.listdir(self.base_dir)):
            lower = name.lower()
            if any(lower.endswith(ext) for ext in exts):
                files.append(name)
        return files

    def get_image_url(self, imagefilename: str) -> str:
        # Image is served by cors_server.py on the same VM
        return f"http://127.0.0.1:9001/{imagefilename}"
