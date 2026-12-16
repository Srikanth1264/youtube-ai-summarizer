"""Loopback-only API and static React entry point; Streamlit stays independent."""
import json
import logging
import mimetypes
import re
import secrets
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from chat_context import build_chat_memory, looks_like_followup, render_citations, retrieval_query
from gemini_health import classify_error, user_message
from live_room import LiveRoomBridge
from rag import (build_transcript_index, pasted_caption_segments,
                 create_answer_chain, get_index_count, get_summary_context,
                 prepare_video_by_id, stream_from_context, youtube_id_generator)
from summary_context import even_sample, summary_prompt, wants_video_summary

PORT = 8765
HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
ORIGINS = {f"http://{host}" for host in HOSTS}
DIST = Path(__file__).resolve().parent / "react_ui" / "dist"
sessions, lock = {}, Lock()
log = logging.getLogger(__name__)
ID = re.compile(r"[A-Za-z0-9_-]{11}")

@lru_cache(maxsize=16)
def prepared(video_id):
    return prepare_video_by_id(video_id)

@lru_cache(maxsize=1)
def bridge():
    return LiveRoomBridge(frame_port=PORT)

_GROUPED = re.compile(r"\[\s*(\[S\d{1,4}\](?:\s*,\s*\[S\d{1,4}\]){1,15})\s*\]", re.I)
_TRUSTED_LINK_SHAPE = re.compile(r"\[\d{2,}:\d{2}\]\(https://www\.youtube\.com/watch\?v=[\w-]{11}&t=\d+s\)")
_SOURCE_ID = re.compile(r"S(\d{1,4})", re.I)

def answer_with_citations(text, vid, docs, *, streaming=False):
    # Ignore model-authored links. Only known source numbers can become player seeks.
    text = _TRUSTED_LINK_SHAPE.sub("", text)
    text = _GROUPED.sub(lambda match: " ".join(f"[[S{item}]]" for item in
                        dict.fromkeys(_SOURCE_ID.findall(match[1]))), text)
    return render_citations(text, vid, docs, streaming=streaming)

_SEEK = re.compile(r"\]\(https://www\.youtube\.com/watch\?v=[\w-]{11}&t=(\d+)s\)")

def cited_sources(documents, answer, is_summary):
    defaults = timestamp_sources(even_sample(documents, 5) if is_summary else documents)
    chosen = {item["seconds"]: item for item in defaults}
    linked = {int(value) for value in _SEEK.findall(answer)}
    for item in timestamp_sources(documents):
        if item["seconds"] in linked:
            chosen.setdefault(item["seconds"], item)
    return sorted(chosen.values(), key=lambda item: item["seconds"])

def timestamp_sources(documents):
    return [{"seconds": d.metadata["start_seconds"], "excerpt": d.page_content.strip()}
            for d in documents if type(d.metadata.get("start_seconds")) is int
            and d.metadata["start_seconds"] >= 0]

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def payload(self, status, obj):
        self.respond(status, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def respond(self, status, body, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; img-src 'self' https://i.ytimg.com; frame-src https://www.youtube-nocookie.com http://127.0.0.1:*; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS:
            return self.payload(403, {"error": "Open the local app on this computer."})
        path = urlsplit(self.path).path
        if path == "/health":
            return self.payload(200, {"ok": True, "ui": DIST.joinpath("index.html").is_file()})
        if path == "/":
            file = DIST / "index.html"
        elif re.fullmatch(r"/assets/[A-Za-z0-9_.-]+", path):
            file = DIST / path.lstrip("/")
        else:
            return self.payload(404, {"error": "Not found."})
        if not file.is_file():
            return self.payload(404, {"error": "React build not found."})
        mime = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file.name)[0]
        return self.respond(200, file.read_bytes(), mime or "application/octet-stream")

    def do_POST(self):
        if (self.headers.get("Host") not in HOSTS or self.headers.get("Origin") not in ORIGINS
                or self.headers.get("Origin") != "http://" + self.headers["Host"]):
            return self.payload(403, {"error": "Open the local app and try again."})
        if self.headers.get_content_type() != "application/json":
            return self.payload(415, {"error": "Expected JSON."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = 262144 if self.path == "/api/video" else 8192
            if not 0 < size <= limit:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError()
        except (ValueError, UnicodeError):
            return self.payload(400, {"error": "Invalid request."})
        try:
            match self.path:
                case "/api/video":
                    return self.load_video(data)
                case "/api/chat" | "/api/voice":
                    session_id = data.get("session")
                    with lock:
                        session = sessions.get(session_id) if isinstance(session_id, str) else None
                    if session is None:
                        return self.payload(404, {"error": "Load the video again to renew this session."})
                    if self.path == "/api/voice":
                        with session["lock"]:
                            token = session.get("voice")
                            if not bridge().usable(token):
                                token = bridge().reserve(session["video"], session["retriever"])
                                session["voice"] = token
                        return self.payload(200, {"url": bridge().url(token)})
                    return self.ask(data, session)
                case _:
                    return self.payload(404, {"error": "Not found."})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            classification = classify_error(exc)
            cause = type(exc.__cause__).__name__ if exc.__cause__ else "none"
            log.warning("React request failed: %s (cause type: %s)", classification, cause)
            if self.path == "/api/video" and classification == "transcript":
                return self.payload(502, {"error": "The server could not fetch usable captions. Paste the YouTube transcript below to continue.", "code": "TRANSCRIPT_UNAVAILABLE"})
            return self.payload(502, {"error": user_message(exc, "Video preparation" if self.path == "/api/video" else "Live voice setup")})

    def load_video(self, data):
        url = data.get("url")
        if not isinstance(url, str) or not 0 < len(url.strip()) <= 2048:
            return self.payload(400, {"error": "Paste a valid YouTube link."})
        try:
            video_id = youtube_id_generator(url.strip())
        except ValueError:
            return self.payload(400, {"error": "Paste a valid YouTube link."})
        if not isinstance(video_id, str) or not ID.fullmatch(video_id):
            return self.payload(400, {"error": "Paste a valid YouTube link."})
        supplied = "transcript" in data
        if supplied:
            try:
                segments = pasted_caption_segments(data["transcript"])
            except ValueError as exc:
                return self.payload(400, {"error": str(exc), "code": "TRANSCRIPT_INVALID"})
            # A pasted transcript is private to this session, never cached by public video ID.
            retriever = build_transcript_index(segments)
        else:
            retriever = prepared(video_id)
        count = get_index_count(retriever)
        if not count:
            return self.payload(422, {"error": "This video has no usable transcript."})
        token = secrets.token_urlsafe(24)
        evicted = None
        with lock:
            if len(sessions) >= 16:
                evicted = sessions.pop(next(iter(sessions)))
            sessions[token] = {"video": video_id, "retriever": retriever, "messages": [], "memory": None, "lock": Lock()}
        if evicted and evicted.get("voice"):
            bridge().revoke(evicted["voice"])
        return self.payload(200, {"session": token, "id": video_id, "chunks": count, "source": "pasted" if supplied else "youtube"})

    def ask(self, data, session):
        q = data.get("question")
        if not isinstance(q, str) or not 0 < len(q.strip()) <= 1500:
            return self.payload(400, {"error": "Enter a question up to 1,500 characters."})
        q = q.strip()
        if not session["lock"].acquire(blocking=False):
            return self.payload(409, {"error": "Wait for the current request to finish."})
        try:
            index, vid = session["retriever"], session["video"]
            memory, recent = build_chat_memory(session["messages"], session["memory"])
            is_summary = wants_video_summary(q)
            stage = "Reading transcript" if is_summary else "Transcript search"
            try:
                if is_summary:
                    docs, sampled = get_summary_context(index)
                    prompt, history = summary_prompt(q, sampled), ""
                else:
                    docs = index.invoke(retrieval_query(q, memory, recent))
                    prompt, sampled = q, False
                    history = memory["prompt"] if looks_like_followup(q) else ""
                stage = "Answer generation"
                if "chain" not in session:
                    session["chain"] = create_answer_chain()
                parts = stream_from_context(session["chain"], docs, prompt, history=history)
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                def send(item):
                    self.wfile.write((json.dumps(item, ensure_ascii=False) + "\n").encode())
                    self.wfile.flush()
                raw = []
                try:
                    for part in parts:
                        raw.append(part)
                        send({"type": "text", "text": answer_with_citations("".join(raw), vid, docs, streaming=True)})
                    answer = answer_with_citations("".join(raw), vid, docs)
                    if not answer.strip():
                        raise RuntimeError("Empty answer")
                except (BrokenPipeError, ConnectionResetError):
                    return
                except Exception as exc:
                    return send({"type": "error", "error": user_message(exc, stage)})
                session["messages"].extend(({"role": "user", "content": q}, {"role": "assistant", "content": answer}))
                if len(session["messages"]) > 200:
                    session["messages"] = session["messages"][-180:]
                    memory = None
                session["memory"] = memory
                send({"type": "done", "text": answer, "sampled": sampled,
                      "sources": cited_sources(docs, answer, is_summary)})
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception as exc:
                return self.payload(502, {"error": user_message(exc, stage)})
        finally:
            session["lock"].release()

if __name__ == "__main__":
    print(f"Ask a YouTube Video: http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
