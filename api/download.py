from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote, urlencode, urlunparse
import json, urllib.request
import yt_dlp


def clean_url(url):
    _u=urlparse(url); _keep={k:v for k,v in parse_qs(_u.query).items() if k in ("v","list","t")}
    return urlunparse(_u._replace(query=urlencode(_keep,doseq=True)))

def extract(url, extra=None):
    """YouTube bot-flags datacenter IPs for some player clients; try several."""
    clients=[None,"android_vr","android","mweb","tv"]
    last=None
    for client in clients:
        opts={"quiet":True,"noplaylist":True}
        if extra: opts.update(extra)
        if client: opts["extractor_args"]={"youtube":{"player_client":[client]}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info=ydl.extract_info(url, download=False)
            if info and (info.get("formats") or info.get("url") or info.get("requested_formats")):
                return info
            last=RuntimeError("no formats from client "+str(client))
        except Exception as e:
            last=e
            if "youtube" not in url.lower() and "youtu.be" not in url.lower():
                raise
    raise last

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q=parse_qs(urlparse(self.path).query)
        url=clean_url((q.get("url") or [""])[0])
        quality=(q.get("quality") or ["high"])[0]
        fmt="b[height<=480]/bv*[height<=480]+ba/b" if quality=="low" else "b/bv*+ba"
        try:
            info=extract(url, {"format":fmt})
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
