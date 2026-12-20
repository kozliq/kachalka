"""Запустить собранную программу с локальной ссылкой, без пользовательских настроек."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
EXE = ROOT / "dist" / ("Kachalka.exe" if WINDOWS else "Kachalka.app/Contents/MacOS/Kachalka")
CLIP = ROOT / "phone" / "bot-hello-winter.mp4"


class Source(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/winter.mp4":
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(CLIP.stat().st_size))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(CLIP.read_bytes())

    do_HEAD = do_GET


def check(home, port):
    folder = home / "Качалка"
    cfg = home / ".kachalka.json"
    cfg.write_text(json.dumps({"rickroll": True, "out_dir": str(folder)}), "utf-8")
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), NO_PROXY="127.0.0.1")
    url = f"http://127.0.0.1:{port}/winter.mp4"
    app = subprocess.Popen([str(EXE), url], env=env, cwd=home)
    try:
        deadline = time.monotonic() + 80
        result = folder / "winter.mp4"
        while time.monotonic() < deadline and app.poll() is None:
            if result.is_file() and result.stat().st_size:
                time.sleep(2)  # после загрузки ffmpeg переупаковывает ролик
                break
            time.sleep(0.25)
        if app.poll() is not None or not result.exists() or result.read_bytes()[4:8] != b"ftyp":
            raise RuntimeError(f"Готовый MP4 не появился, код завершения программы {app.poll()}")
        # При автозапуске новое окно записывает выбранное качество, классическое — нет.
        webview = json.loads(cfg.read_text("utf-8")).get("quality") == "1080p"
        print(f"Bundled app: {result.stat().st_size} bytes, WebView={webview}", flush=True)
        if not webview:
            if WINDOWS:
                from webview.platforms import winforms

                if winforms.renderer != "edgechromium":
                    print("WebView2 отсутствует, проверено классическое окно.")
                    return
            raise RuntimeError("Открылось резервное окно вместо нового интерфейса")
    finally:
        if app.poll() is None:
            if WINDOWS:  # у PyInstaller --onefile есть родительский и дочерний процессы
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(app.pid)], check=False)
            else:
                app.terminate()
            app.wait(timeout=15)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Source) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            check(Path(tmp), server.server_port)
        finally:
            server.shutdown()
