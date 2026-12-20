"""Локальная медиатека. В интерфейс уходят только файлы из выбранной папки."""

import hashlib
import os
import re
import subprocess
import sys
import threading
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import token_urlsafe
from socketserver import TCPServer

TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
}
THUMBS = threading.BoundedSemaphore(2)


def file_id(path, stat):
    stamp = f"{path}\0{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}"
    return hashlib.sha256(os.fsencode(stamp)).hexdigest()[:32]


class Library:
    def __init__(self, folder, ffmpeg):
        self.folder = folder
        self.ffmpeg = ffmpeg
        self._files = {}
        self.cover = lru_cache(maxsize=128)(self._cover)

    def scan(self, latest=None):
        items, files = [], {}
        for path in self.folder.iterdir():
            ext = path.suffix.lower()
            if ext not in TYPES or path.name.startswith(".") or path.is_symlink():
                continue
            if re.search(r"\.(tidy|part|temp|f\d+[\w-]*)\.[^.]+$", path.name, re.IGNORECASE):
                continue
            try:
                stat = path.stat()
                if not stat.st_size or not path.is_file():
                    continue
            except OSError:
                continue
            key = file_id(path, stat)
            files[key] = path
            items.append(
                dict(
                    id=key,
                    title=path.stem,
                    name=path.name,
                    size=stat.st_size,
                    audio=TYPES[ext].startswith("audio/"),
                    src=f"media/{key}",
                    cover=f"cover/{key}",
                    time=stat.st_mtime,
                    latest=path == latest,
                )
            )
        self._files = files
        return sorted(items, key=lambda it: (it["latest"], it["time"]), reverse=True)

    def resolve(self, key):
        path = self._files.get(key)
        if path and path.parent == self.folder and not path.is_symlink() and path.is_file():
            if file_id(path, path.stat()) == key:
                return path
        raise FileNotFoundError("Файл переместили или заменили")

    def _cover(self, key):
        """Первая картинка ролика или встроенная обложка MP3. Ничего не пишем на диск."""
        if not self.ffmpeg:
            return b""
        with THUMBS:
            path = self.resolve(key)
            try:
                data = subprocess.run(
                    [
                        self.ffmpeg,
                        "-nostdin",
                        "-v",
                        "error",
                        "-protocol_whitelist",
                        "file,pipe",
                        "-format_whitelist",
                        "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,mp3,ogg,wav",
                        "-threads",
                        "1",
                        "-i",
                        str(path),
                        "-an",
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale=640:400:force_original_aspect_ratio=decrease,thumbnail=12",
                        "-c:v",
                        "mjpeg",
                        "-q:v",
                        "4",
                        "-threads",
                        "1",
                        "-f",
                        "image2pipe",
                        "-",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=9,
                    check=False,
                    creationflags=0x08000000 if sys.platform == "win32" else 0,
                )
                return data.stdout if data.returncode == 0 else b""
            except (OSError, subprocess.TimeoutExpired):
                return b""


def byte_range(header, size):
    if not header:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", header)
    if not match or not any(match.groups()):
        raise ValueError
    start, end = match.groups()
    if not start:
        start, end = max(0, size - int(end)), size - 1
    else:
        start, end = int(start), min(size - 1, int(end)) if end else size - 1
    if start > end:
        raise ValueError
    return start, end


class LocalServer(ThreadingHTTPServer):
    """Только 127.0.0.1, случайные порт и адрес на время жизни окна.

    Никакого произвольного пути в запросе. Статика по списку, медиа по id,
    действия только POST из этого же окна с проверкой Origin.
    """

    request_queue_size = 24

    def server_bind(self):
        # HTTPServer делает обратный DNS-запрос даже для 127.0.0.1. Без сети
        # это задерживает появление окна, а локальному плееру имя не требуется.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def __init__(self, app, root):
        super().__init__(("127.0.0.1", 0), Handler)
        self.app = app
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.prefix = f"/{token_urlsafe(32)}/"
        self.url = self.origin + self.prefix
        self.assets = {
            name: root / "ui" / name for name in ("index.html", "skin.css", "common.js", "desktop.js")
        }
        for name in ("animation.gif", "cat.gif", "vibe.gif", "rick.gif"):
            self.assets[name] = root / name
        self.assets["winter/valley.png"] = root / "ui" / "winter" / "valley.png"
        for name in ("sled", "santa", "cocoa", "disco"):
            for ext in ("gif", "png"):
                asset = f"winter/{name}.{ext}"
                self.assets[asset] = root / "ui" / asset


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass  # Не оставляем в логах адрес окна и его содержимое.

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self'; "
            "media-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        super().end_headers()

    def route(self):
        if self.headers.get("Host") != self.server.host or not self.path.startswith(self.server.prefix):
            return None
        return self.path[len(self.server.prefix) :] or "index.html"

    def respond(self, data, kind, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def media(self, path, key):
        with path.open("rb") as stream:
            stat = os.fstat(stream.fileno())
            if file_id(path, stat) != key:
                raise FileNotFoundError
            size = stat.st_size
            header = self.headers.get("Range")
            try:
                first, last = byte_range(header, size)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(206 if header else 200)
            self.send_header("Content-Type", TYPES[path.suffix.lower()])
            self.send_header("Accept-Ranges", "bytes")
            if header:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            left = last - first + 1
            self.send_header("Content-Length", str(left))
            self.end_headers()
            if self.command == "HEAD":
                return
            stream.seek(first)
            while left > 0:
                chunk = stream.read(min(left, 256 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_GET(self):
        route = self.route()
        try:
            if route in self.server.assets:
                asset = self.server.assets[route]
                kind = {
                    ".css": "text/css",
                    ".png": "image/png",
                    ".js": "text/javascript",
                    ".gif": "image/gif",
                    ".html": "text/html; charset=utf-8",
                }[asset.suffix]
                return self.respond(asset.read_bytes(), kind)
            if route and re.fullmatch(r"(media|cover)/[a-f0-9]{32}", route):
                media, key = route.split("/")
                library = self.server.app.library
                path = library.resolve(key)
                if media == "media":
                    return self.media(path, key)
                data = library.cover(key)
                return self.respond(data, "image/jpeg", 200 if data else 204)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except OSError:
            pass
        self.send_error(404)

    do_HEAD = do_GET

    def do_POST(self):
        import json

        if (
            self.route() != "api"
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 32768:
                return self.send_error(413)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                return self.send_error(400)
            result = self.server.app.command(data)
        except (ValueError, KeyError, TypeError):
            result = {"error": "Проверь ссылку и попробуй ещё раз."}
        except OSError:
            result = {"error": "Не могу открыть файл или папку. Проверь доступ и обнови список."}
        try:
            self.respond(json.dumps(result).encode(), "application/json")
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
