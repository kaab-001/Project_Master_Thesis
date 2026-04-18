from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path("/home/kaab001/nikunj/state-aware-sync/merged2")

class CORSRequestHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        rel = path.lstrip("/")
        return str(ROOT / rel)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "X-Requested-With, Content-Type, Accept")
        super().end_headers()

if __name__ == "__main__":
    httpd = HTTPServer(("0.0.0.0", 9001), CORSRequestHandler)
    httpd.serve_forever()
