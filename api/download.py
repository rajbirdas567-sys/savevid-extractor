from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
import json, urllib.request
import yt_dlp

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q=parse_qs(urlparse(self.path).query)
        url=(q.get("url") or [""])[0]
        quality=(q.get("quality") or ["high"])[0]
        fmt="b[height<=480]/bv*[height<=480]+ba/b" if quality=="low" else "b/bv*+ba"
        try:
            with yt_dlp.YoutubeDL({"quiet":True,"noplaylist":True,"format":fmt}) as ydl:
                info=ydl.extract_info(url, download=False)
            direct=info.get("url")
            if not direct:
                req=info.get("requested_formats") or []
                direct=req[0].get("url") if req else None
            if not direct: raise RuntimeError("no direct stream found")
            title=(info.get("title") or "savevid-video")[:60]
            req=urllib.request.Request(direct, headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=50) as r:
                self.send_response(200)
                self.send_header("Content-Type","video/mp4")
                cl=r.headers.get("Content-Length")
                if cl: self.send_header("Content-Length",cl)
                self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(title+".mp4"))
                self.send_header("Access-Control-Allow-Origin","*")
                self.end_headers()
                while True:
                    chunk=r.read(1<<20)
                    if not chunk: break
                    self.wfile.write(chunk)
        except Exception as e:
            try:
                body=json.dumps({"error":str(e)[:300]}).encode()
                self.send_response(500)
                self.send_header("Content-Type","application/json")
                self.send_header("Access-Control-Allow-Origin","*")
                self.end_headers(); self.wfile.write(body)
            except Exception:
                pass
