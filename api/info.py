from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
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
        url=(q.get("url") or [""])[0]
        url=clean_url(url)
        try:
            info=extract(url)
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
