#!/usr/bin/env python3
"""SaveVid extractor backend: yt-dlp info + download (high/low quality).
Run: pip install yt-dlp && python3 app.py   (PORT env, default 8080)
Endpoints:
  GET /api/info?url=...                 -> title, thumbnail, high/low format info
  GET /api/download?url=...&quality=high|low -> streams the video file
"""
import json, os, subprocess, sys, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

def ytdlp_json(url):
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-j", "--no-playlist", url],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "extractor failed").strip().splitlines()[-1][:300])
    return json.loads(r.stdout.splitlines()[0])

def pick(formats, quality):
    vids = [f for f in formats if f.get("vcodec") not in (None, "none") and f.get("height")]
    if not vids:
        return None
    vids.sort(key=lambda f: f["height"])
    if quality == "low":
        low = [f for f in vids if f["height"] <= 480] or vids[:1]
        return low[-1]
    return vids[-1]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
    def do_OPTIONS(self):
        self.send_response(204); self.cors(); self.end_headers()
    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code); self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        url = (q.get("url") or [""])[0]
        try:
            if u.path == "/api/info":
                if not url: return self.send_json({"error": "url required"}, 400)
                info = ytdlp_json(url)
                fmts = info.get("formats") or []
                hi, lo = pick(fmts, "high"), pick(fmts, "low")
                slim = lambda f: None if not f else {
                    "height": f.get("height"), "ext": f.get("ext"),
                    "filesize": f.get("filesize") or f.get("filesize_approx")}
                return self.send_json({
                    "title": info.get("title"), "uploader": info.get("uploader"),
                    "duration": info.get("duration"), "thumbnail": info.get("thumbnail"),
                    "formats": fmts, "high": slim(hi), "low": slim(lo)})
            if u.path == "/api/download":
                if not url: return self.send_json({"error": "url required"}, 400)
                quality = (q.get("quality") or ["high"])[0]
                fmt = ("bv*[height<=480]+ba/b[height<=480]/b" if quality == "low"
                       else "bv*+ba/b")
                with tempfile.TemporaryDirectory() as td:
                    out = os.path.join(td, "video.%(ext)s")
                    r = subprocess.run([sys.executable, "-m", "yt_dlp", "--no-playlist",
                                        "-f", fmt, "--merge-output-format", "mp4",
                                        "-o", out, url],
                                       capture_output=True, text=True, timeout=1800)
                    files = [os.path.join(td, f) for f in os.listdir(td)]
                    if r.returncode != 0 or not files:
                        raise RuntimeError((r.stderr or "download failed").strip().splitlines()[-1][:300])
                    path = max(files, key=os.path.getsize)
                    size = os.path.getsize(path)
                    self.send_response(200); self.cors()
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Content-Length", str(size))
                    self.send_header("Content-Disposition",
                                     "attachment; filename*=UTF-8''" + quote("savevid-" + quality + ".mp4"))
                    self.end_headers()
                    with open(path, "rb") as fh:
                        while chunk := fh.read(1 << 20):
                            self.wfile.write(chunk)
                return
            if u.path in ("/", "/health"):
                return self.send_json({"ok": True, "service": "savevid-extractor"})
            return self.send_json({"error": "not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)[:300]}, 500)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"SaveVid extractor on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
