import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote

PORT = 3000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        p = unquote(self.path.split("?")[0])

        if p == "/health":
            self.respond(200, {"status": "ok", "port": PORT})
            return

        if p in ("/", "", "/gazetalk.html", "/index.html"):
            self.serve_file(os.path.join(BASE_DIR, "gazetalk.html"))
            return

        # 放行 /data/ 下的静态资源（JSON、图片等），与 Vercel 目录行为一致
        if p.startswith("/data/"):
            rel = p.lstrip("/")
            full = os.path.normpath(os.path.join(BASE_DIR, rel))
            if full.startswith(os.path.join(BASE_DIR, "data") + os.sep):
                self.serve_file(full)
                return

        self.respond(404, {"error": f"not found: {p}"})

    def serve_file(self, filepath):
        if not os.path.isfile(filepath):
            self.respond(404, {"error": "file not found"})
            return

        ctype, _ = mimetypes.guess_type(filepath)
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/json":
            ctype += "; charset=utf-8"

        with open(filepath, "rb") as f:
            data = f.read()

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.cors()
        self.end_headers()
        self.wfile.write(data)

    def respond(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.cors()
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    print(f"  Port: {PORT}")
    print(f"  Mode: Static Offline Server (No LLM)")
    print(f"  GazeTalk running at http://localhost:{PORT}\n")
    server = HTTPServer(("localhost", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
        server.server_close()