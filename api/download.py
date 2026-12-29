from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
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
            self.send_response(302)
            self.send_header("Location",direct)
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers()
        except Exception as e:
            body=json.dumps({"error":str(e)[:300]}).encode()
            self.send_response(500)
            self.send_header("Content-Type","application/json")
            self.send_header("Access-Control-Allow-Origin","*")
            self.end_headers(); self.wfile.write(body)
