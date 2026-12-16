"""Opt-in Render gateway. The local React and Streamlit commands are unchanged."""
import asyncio
import hmac
import json
import os
import re
import threading
from collections import deque
from http.server import ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import httpx
from websockets.asyncio.client import connect
from react_api import Handler, PORT, bridge

SITE = os.getenv("PREVIEW_SITE_ORIGIN", "").rstrip("/")
BACKEND = os.getenv("PREVIEW_BACKEND_ORIGIN", os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
CODE = os.getenv("PREVIEW_ACCESS_CODE", "")
PUBLIC_DEMO = os.getenv("PREVIEW_PUBLIC_DEMO") == "1"
BOOTSTRAP = os.getenv("PREVIEW_ALLOW_BOOTSTRAP") == "1"
LOCAL = f"http://127.0.0.1:{PORT}"
VOICE = re.compile(r"/(room|socket)/[A-Za-z0-9_-]{32}\Z")
API = {"/api/video", "/api/chat", "/api/voice"}
WINDOW = deque()
STARTS = deque()
TRIES = deque()
MAX_CALLS = 35
PUBLIC_LIMITS = {"/api/video": 20, "/api/chat": 80, "/api/voice": 30}
PUBLIC_DAILY = {path: deque() for path in PUBLIC_LIMITS}
PUBLIC_VOICE_STARTS = deque()
PAGE = Path(__file__).with_name("live_room.html")

def trusted_origin(value):
    p = urlsplit(value)
    return bool(p.netloc and not p.username and not p.password and not p.path and
                not p.query and not p.fragment and
                (p.scheme == "https" or p.scheme == "http" and p.hostname == "127.0.0.1"))

def permit(queue, limit, seconds=3600):
    now = monotonic()
    while queue and now - queue[0] >= seconds:
        queue.popleft()
    if len(queue) >= limit:
        return False
    queue.append(now)
    return True

def configured():
    return trusted_origin(SITE) and trusted_origin(BACKEND) and (PUBLIC_DEMO or len(CODE) >= 20)

def valid_code(value):
    return len(value) <= 256 and hmac.compare_digest(value.encode(), CODE.encode())

def allowed_site(headers):
    return configured() and headers.get("origin") == SITE

def cap_headers(scope):
    return {key.decode("latin1"): value.decode("latin1") for key, value in scope["headers"]}

async def result(send, code, value=None, cors=False, html=False, extra=()):
    if value is None:
        body = b""
    elif html:
        body = value.encode()
    else:
        body = json.dumps(value).encode()
    headers = [(b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
               (b"referrer-policy", b"no-referrer"),
               (b"content-type", b"text/html; charset=utf-8" if html else b"application/json")]
    if cors:
        headers.extend(cors_headers())
    headers.extend(extra)
    await send({"type": "http.response.start", "status": code, "headers": headers})
    await send({"type": "http.response.body", "body": body})

def cors_headers():
    return [(b"access-control-allow-origin", SITE.encode()), (b"vary", b"Origin"),
            (b"access-control-allow-methods", b"POST, OPTIONS"),
            (b"access-control-allow-headers", b"content-type, x-preview-code")]

async def read_json(receive, limit=8192):
    body = bytearray()
    while True:
        event = await receive()
        if event["type"] != "http.request":
            raise ValueError()
        body.extend(event.get("body", b""))
        if len(body) > limit:
            raise ValueError()
        if not event.get("more_body"):
            obj = json.loads(body)
            if not isinstance(obj, dict):
                raise ValueError()
            encoded = json.dumps(obj, ensure_ascii=False).encode()
            if len(encoded) > limit:
                raise ValueError()
            return encoded

async def http(scope, receive, send):
    headers = cap_headers(scope)
    path, method = scope["path"], scope["method"]
    if path == "/health" and method == "GET":
        return await result(send, 200 if configured() or BOOTSTRAP else 503, {"ready": configured()})
    if not configured() or headers.get("host") != urlsplit(BACKEND).netloc:
        return await result(send, 403, {"error": "Preview not configured."})
    if path in API:
        if not allowed_site(headers):
            return await result(send, 403, {"error": "Open the authorized Sites preview."})
        if method == "OPTIONS":
            return await result(send, 204, cors=True)
        if method != "POST":
            return await result(send, 405, {"error": "Use POST."}, cors=True)
        if not PUBLIC_DEMO and not valid_code(headers.get("x-preview-code", "")):
            if not permit(TRIES, 8, 60):
                return await result(send, 429, {"error": "Too many attempts. Wait a minute."}, cors=True)
            return await result(send, 401, {"error": "Check your preview access code."}, cors=True)
        if not permit(WINDOW, MAX_CALLS):
            return await result(send, 429, {"error": "Preview limit reached. Try again later."}, cors=True)
        if headers.get("content-type", "").split(";")[0].lower() != "application/json":
            return await result(send, 415, {"error": "JSON required."}, cors=True)
        try:
            body = await read_json(receive, 262144 if path == "/api/video" else 8192)
        except (ValueError, UnicodeError):
            return await result(send, 400, {"error": "Invalid request."}, cors=True)
        if PUBLIC_DEMO and not permit(PUBLIC_DAILY[path], PUBLIC_LIMITS[path], 86400):
            return await result(send, 429, {"error": "The public demo has reached its daily limit. Try again later."}, cors=True)
        forwarded = {"Origin": LOCAL, "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=httpx.Timeout(100,connect=5),trust_env=False) as client:
            try:
                upstream = await client.send(client.build_request("POST", LOCAL+path, content=body,
                                                                  headers=forwarded),stream=True)
            except httpx.HTTPError:
                return await result(send, 502, {"error": "The Python backend is unavailable."}, cors=True)
            try:
                if path == "/api/voice" and upstream.status_code == 200:
                    try:
                        url=urlsplit(json.loads(await upstream.aread())["url"])
                        if not VOICE.fullmatch(url.path) or not url.path.startswith("/room/"):
                            raise ValueError()
                    except (ValueError,TypeError,KeyError):
                        return await result(send,502,{"error":"Voice room could not start."},cors=True)
                    return await result(send,200,{"url":BACKEND+url.path},cors=True)
                hdrs=cors_headers()+[(b"cache-control",b"no-store"),(b"x-content-type-options",b"nosniff"),
                      (b"content-type",upstream.headers.get("content-type","application/json").encode())]
                await send({"type":"http.response.start","status":upstream.status_code,"headers":hdrs})
                async for chunk in upstream.aiter_bytes():
                    await send({"type":"http.response.body","body":chunk,"more_body":True})
                await send({"type":"http.response.body","body":b""})
            finally:
                await upstream.aclose()
        return
    if method=="GET" and (m:=VOICE.fullmatch(path)) and m[1]=="room":
        token=path.rsplit("/",1)[-1]
        if not bridge().usable(token):
            return await result(send,404,{"error":"Load a video again for a new voice session."})
        ws_origin=BACKEND.replace("https:", "wss:").replace("http:", "ws:")
        csp=(f"default-src 'none'; frame-ancestors {SITE}; connect-src {ws_origin}; "
             "script-src 'unsafe-inline' blob:; style-src 'unsafe-inline'; worker-src blob:; "
             "base-uri 'none'; form-action 'none'")
        return await result(send,200,PAGE.read_text(encoding="utf-8"),html=True,
                            extra=((b"content-security-policy",csp.encode()),))
    return await result(send,404,{"error":"Not found."})

async def socket(scope, receive, send):
    if (await receive())["type"] != "websocket.connect":
        return
    headers=cap_headers(scope)
    path=scope["path"]
    if (not configured() or headers.get("origin")!=BACKEND or
            headers.get("host")!=urlsplit(BACKEND).netloc or not VOICE.fullmatch(path) or
            not path.startswith("/socket/") or not bridge().usable(path.rsplit("/",1)[-1]) or
            not (permit(PUBLIC_VOICE_STARTS,6,86400) if PUBLIC_DEMO else permit(STARTS,8))):
        return await send({"type":"websocket.close","code":1008})
    b=bridge()
    try:
        async with connect(f"ws://127.0.0.1:{b.port}"+path,origin=f"http://127.0.0.1:{b.port}",
                           open_timeout=8,max_size=1048576) as upstream:
            await send({"type":"websocket.accept"})
            async def inbound():
                while True:
                    msg=await receive()
                    if msg["type"]=="websocket.disconnect":
                        return
                    if msg.get("text")=="stop":
                        await upstream.send("stop")
                        return
                    data=msg.get("bytes")
                    if data and len(data)<=8192 and len(data)%2==0:
                        await upstream.send(data)
            async def outbound():
                async for msg in upstream:
                    await send({"type":"websocket.send",("text" if isinstance(msg,str) else "bytes"):msg})
            tasks={asyncio.create_task(inbound()),asyncio.create_task(outbound())}
            try:
                await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
    except Exception:
        pass
    await send({"type":"websocket.close","code":1000})

async def app(scope, receive, send):
    if scope["type"]=="http":
        await http(scope,receive,send)
    elif scope["type"]=="websocket":
        await socket(scope,receive,send)

if __name__=="__main__":
    import uvicorn
    if not configured() and not BOOTSTRAP:
        raise SystemExit("Set the preview origins and a strong access code in the host dashboard.")
    local=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    threading.Thread(target=local.serve_forever,daemon=True).start()
    uvicorn.run(app,host=os.getenv("PREVIEW_BIND_HOST") or ("0.0.0.0" if os.getenv("RENDER") else "127.0.0.1"),
                port=int(os.getenv("PORT","8080")),lifespan="off",proxy_headers=False,
                access_log=False,ws_max_size=8192,ws_max_queue=16,limit_concurrency=24)
