from __future__ import annotations
import mimetypes,os
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
from wsgiref.simple_server import make_server
from api.cloud import CloudApp,CloudStore,CloudConfigError

class CloudSite:
    ASSETS={"index.html","cloud-index.html","panel.html","panel.js","cloud-oferta.html","cloud-realizacje.html","cloud-proces.html","cloud-wycena.html","cloud-faq.html"}
    ORDER_ASSETS={"index.html","app.js","styles.css"}
    def __init__(self,api):
        self.api=api
        root=Path(__file__).resolve().parents[1]
        self.public=(root/"web").resolve()
        self.order=(root/"apps"/"web").resolve()
    def __call__(self,env,start):
        path=env.get("PATH_INFO","/")
        if path.startswith("/api/") or path=="/healthz": return self.api(env,start)
        method=env.get("REQUEST_METHOD","GET").upper()
        if method not in {"GET","HEAD"}: return self.reply(start,"405 Method Not Allowed",b"Method not allowed","text/plain")
        if "\\" in path or "\x00" in path: return self.reply(start,"400 Bad Request",b"Bad path","text/plain")
        if path in {"/zamowienie","/zamowienie/"}: root=self.order; name="index.html"
        elif path.startswith("/zamowienie/"): root=self.order; name=path.removeprefix("/zamowienie/")
        elif path in {"/","/panel","/panel/"}: root=self.public; name="cloud-index.html" if path=="/" else "panel.html"
        elif path in {"/cloud-index.html","/cloud-oferta.html","/cloud-realizacje.html","/cloud-proces.html","/cloud-wycena.html","/cloud-faq.html"}: root=self.public; name=path.lstrip("/")
        elif path.startswith("/panel/"): root=self.public; name=path.removeprefix("/panel/")
        elif path in {"/app.js","/styles.css"}: root=self.order; name=path.lstrip("/")
        else: return self.reply(start,"404 Not Found",b"Not found","text/plain")
        parsed=PurePosixPath(name)
        allowed=self.ORDER_ASSETS if root==self.order else self.ASSETS
        if parsed.is_absolute() or len(parsed.parts)!=1 or parsed.name not in allowed:
            return self.reply(start,"404 Not Found",b"Not found","text/plain")
        target=(root/parsed.name).resolve()
        if not target.is_relative_to(root) or not target.is_file(): return self.reply(start,"404 Not Found",b"Not found","text/plain")
        try: body=target.read_bytes()
        except OSError: return self.reply(start,"503 Service Unavailable",b"Unavailable","text/plain")
        kind=mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if kind.startswith("text/") or kind in {"application/javascript"}: kind+="; charset=utf-8"
        headers=[("Content-Type",kind),("Content-Length",str(len(body))),("Cache-Control","no-store" if target.suffix==".html" else "public, max-age=300"),("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),("Referrer-Policy","no-referrer"),("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),("Permissions-Policy","camera=(), microphone=(), geolocation=()")]
        start("200 OK",headers); return [b"" if method=="HEAD" else body]
    @staticmethod
    def reply(start,status,body,kind):
        start(status,[("Content-Type",kind+"; charset=utf-8"),("Content-Length",str(len(body))),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),("Referrer-Policy","no-referrer"),("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'"),("Permissions-Policy","camera=(), microphone=(), geolocation=()")]); return [body]

def create_app():
    url=os.environ.get("DATABASE_URL","")
    email=os.environ.get("ASTRA_ADMIN_EMAIL"); password=os.environ.get("ASTRA_ADMIN_PASSWORD")
    origin=os.environ.get("ASTRA_ALLOWED_ORIGIN","")
    if not url: raise CloudConfigError("DATABASE_URL is required")
    if not email or not password: raise CloudConfigError("ASTRA_ADMIN_EMAIL and ASTRA_ADMIN_PASSWORD are required")
    parsed_origin=urlsplit(origin)
    if parsed_origin.scheme!="https" or not parsed_origin.hostname or parsed_origin.username or parsed_origin.password or parsed_origin.path not in ("","/") or parsed_origin.query or parsed_origin.fragment:
        raise CloudConfigError("ASTRA_ALLOWED_ORIGIN must be an HTTPS origin without a path")
    store=CloudStore(url); store.initialize()
    store.bootstrap_admin(email,password)
    registration_enabled=os.environ.get("ASTRA_PUBLIC_REGISTRATION_ENABLED","false").lower()=="true"
    api=CloudApp(store,allowed_origin=origin,secure_cookie=True,registration_enabled=registration_enabled)
    return CloudSite(api)

def main():
    app=create_app(); host=os.environ.get("HOST","0.0.0.0"); port=int(os.environ.get("PORT","10000"))
    if not 1<=port<=65535: raise SystemExit("Invalid PORT")
    with make_server(host,port,app) as server: server.serve_forever()
if __name__=="__main__": main()
