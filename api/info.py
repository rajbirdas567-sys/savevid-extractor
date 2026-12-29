from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
import yt_dlp

def pick(formats, quality):
    vids=[f for f in formats if f.get("vcodec") not in (None,"none") and f.get("height")]
    if not vids: return None
    vids.sort(key=lambda f:f["height"])
    if quality=="low":
        low=[f for f in vids if f["height"]<=480] or vids[:1]
        return low[-1]
    return vids[-1]

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q=parse_qs(urlparse(self.path).query)
        url=(q.get("url") or [""])[0]
        try:
            with yt_dlp.YoutubeDL({"quiet":True,"noplaylist":True}) as ydl:
                info=ydl.extract_info(url, download=False)
            fmts=info.get("formats") or []
            slim=lambda f: None if not f else {"height":f.get("height"),"ext":f.get("ext"),"filesize":f.get("filesize") or f.get("filesize_approx")}
            body=json.dumps({"title":info.get("title"),"uploader":info.get("uploader"),"duration":info.get("duration"),"thumbnail":info.get("thumbnail"),"formats":[],"high":slim(pick(fmts,"high")),"low":slim(pick(fmts,"low"))}).encode()
            code=200
        except Exception as e:
            body=json.dumps({"error":str(e)[:300]}).encode(); code=500
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Access-Control-Allow-Origin","*")
        self.end_headers(); self.wfile.write(body)
