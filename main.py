"""Качалка видео: вставил ссылку → нажал «Скачать» → mp4 на Рабочем столе.

Видео сохраняется так, чтобы открывалось в QuickTime (H.264 + AAC в mp4).
В режиме «MP3» качается только звук и перегоняется в mp3 с обложкой.

Пасхалка: при самом первом скачивании Качалка крутит «русскую рулетку» —
вместо видео может скачаться Never Gonna Give You Up.
Следующее скачивание всегда честное.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageSequence
import yt_dlp

# внутри собранной программы (exe / .app) файлы лежат во временной папке
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
GIF_PATH = APP_DIR / "animation.gif"
CAT_PATH = APP_DIR / "cat.gif"          # котик в наушниках — пока качается звук
VIBE_PATH = APP_DIR / "vibe.gif"        # кот в наушниках кивает — если трек дольше 2 минут
RICK_PATH = APP_DIR / "rick.gif"        # Рик танцует — тебя зарикроллили
DENO_PATH = APP_DIR / ("deno.exe" if sys.platform == "win32" else "deno")   # для задачек YouTube
LONG_TRACK = 120                        # секунд
RICK_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
FEEDBACK_MAIL = "hello@flownote.cc"
FEEDBACK_BOT = "https://t.me/kachalka_videobot?start=feedback"    # бот сам спросит, что не так
RICK_COUNT = "https://kachalka.flownote.cc/api/rickroll"   # счётчик зарикролленных, без личных данных
CONFIG = Path.home() / ".kachalka.json"
IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def desktop_dir():
    """Настоящий Рабочий стол (на Windows он бывает внутри OneDrive)."""
    if IS_WIN:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)
            if buf.value and os.path.isdir(buf.value):
                return Path(buf.value)
        except Exception:
            pass
    d = Path.home() / "Desktop"
    return d if d.exists() else Path.home()


AUDIO = "MP3"
QUALITIES = ["1080p", "720p", "480p", AUDIO]


def load_config():
    try:
        cfg = json.loads(CONFIG.read_text("utf-8"))
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def save_config(**values):
    cfg = load_config()
    cfg.update(values)
    try:
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False), "utf-8")
    except Exception:
        pass


_cfg = load_config()
OUT_DIR = Path(_cfg["out_dir"]) if isinstance(_cfg.get("out_dir"), str) and _cfg["out_dir"] else desktop_dir() / "Качалка"
QUALITY = _cfg.get("quality") if _cfg.get("quality") in QUALITIES else QUALITIES[0]

# в собранной программе без консоли stdout/stderr пустые — yt-dlp на это падает
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

# цвета
BG = "#14101c"
PANEL = "#1f1829"
BORDER = "#3a2f52"
TEXT = "#f0ebee"
TEXT_2 = "#b8afb6"
ACCENT = "#7c3aed"
ACCENT_HOVER = "#8b5cf6"
BAR = "#a78bfa"
OK = "#7fd88f"
ERR = "#ff8a8a"

GIF_W, GIF_H = 480, 240
IDLE_VIDEO = "Вставь ссылку —\nи челик побежит за файлами"
IDLE_AUDIO = "Вставь ссылку —\nи котик врубит музыку"
RICKROLLED = "Хаха, тебя зарикроллили ♪ Жми «Скачать» ещё раз — теперь честно"


def find_ffmpeg():
    """Сначала свой ffmpeg из комплекта программы, потом системный."""
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    for p in (shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if p and os.path.exists(p):
            return p
    return None


def tidy_mp4(path, ffmpeg):
    """Переупаковывает mp4 без перекодирования.

    TikTok иногда пишет видеодорожку со странным масштабом времени,
    и QuickTime/Finder видят в файле только звук. Переупаковка это лечит.
    """
    if not (path and ffmpeg and path.lower().endswith(".mp4") and os.path.exists(path)):
        return
    tmp = path[:-4] + ".tidy.mp4"
    flags = 0x08000000 if IS_WIN else 0   # CREATE_NO_WINDOW: без чёрного окна на Windows
    try:
        r = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y", "-i", path, "-map", "0",
                            "-c", "copy", "-video_track_timescale", "90000",
                            "-movflags", "+faststart", tmp],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=flags, timeout=600)
        if r.returncode == 0 and os.path.getsize(tmp) > 0:
            os.replace(tmp, path)
    except Exception:
        pass
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass


def fmt_time(sec):
    if sec is None:
        return ""
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def fmt_speed(bps):
    if not bps:
        return ""
    mb = bps / 1024 / 1024
    return f"{mb:.1f} МБ/с" if mb >= 1 else f"{bps / 1024:.0f} КБ/с"


NET_ERRORS = ("getaddrinfo", "name or service not known", "nodename nor servname",
              "failed to resolve", "name resolution", "timed out", "connection reset",
              "connection refused", "network is unreachable", "unable to connect",
              "connection aborted", "remote end closed", "ssl")
VPN_HINT = "Включи VPN для всего компьютера (не расширение в браузере) и попробуй ещё раз."


def friendly_error(raw):
    """Переводит ошибку yt-dlp на понятный язык."""
    m = raw.lower()
    if any(s in m for s in NET_ERRORS):
        return "Нет связи с сайтом — похоже, он заблокирован у провайдера. " + VPN_HINT
    if "confirm your age" in m or "age-restricted" in m or "inappropriate for some users" in m:
        return "Это видео 18+: YouTube отдаёт его только после входа в аккаунт — Качалке его не скачать."
    if "sign in to confirm" in m or "not a bot" in m:
        return "YouTube просит подтвердить, что ты не робот. Смени сервер VPN или попробуй позже."
    if "http error 404" in m or "http error 410" in m:
        return "Видео не найдено. Проверь ссылку — возможно, ролик удалили."
    if "http error 403" in m:
        return "Сайт закрыл доступ. Проверь, открывается ли ролик без входа в аккаунт."
    if "unsupported url" in m:
        return "Эта ссылка не поддерживается. Проверь, что это ссылка на само видео."
    if "private" in m or "log in" in m or "login" in m or "sign in" in m:
        return "Видео закрытое или доступно только после входа на сайт."
    if "unavailable" in m or "not available" in m or "removed" in m:
        return "Видео недоступно: его удалили или закрыли в твоей стране. " + VPN_HINT
    if "unexpected response" in m or "unable to extract" in m or "report this issue" in m:
        return "Сайт не отдал видео — так бывает из-за блокировок. " + VPN_HINT + \
               " Не помогло — скачай свежую версию Качалки."
    return raw.replace("ERROR: ", "")[:140]


def count_rickroll():
    """Сообщает сайту «+1 зарикролленный». Только пустой запрос, без ссылок и личных данных."""
    def go():
        try:
            import ssl
            import urllib.request
            import certifi
            req = urllib.request.Request(RICK_COUNT, data=b"", method="POST",
                                         headers={"User-Agent": "Kachalka"})
            ctx = ssl.create_default_context(cafile=certifi.where())
            urllib.request.urlopen(req, timeout=10, context=ctx).read()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def first_video(info):
    if info.get("_type") == "playlist":
        info = next((e for e in info.get("entries") or [] if e), None)
        if not info:
            raise yt_dlp.utils.DownloadError("В плейлисте нет видео")
    return info


class Downloader(threading.Thread):
    """Качает в фоне и шлёт события в очередь, окно их читает."""

    def __init__(self, url, events, quality="1080p", rick=False, out_dir=None):
        super().__init__(daemon=True)
        self.url = url
        self.out_dir = out_dir or OUT_DIR
        self.rick = rick        # выпал рикролл: вместо этого видео качаем Рика
        self.events = events
        self.audio = quality == AUDIO
        self.height = 0 if self.audio else int(quality.rstrip("p"))
        self.weights = {}       # format_id → доля от общего размера
        self.done_share = 0.0   # сколько уже скачано целыми частями
        self.current = None

    def send(self, kind, **data):
        self.events.put((kind, data))

    def hook(self, d):
        fid = (d.get("info_dict") or {}).get("format_id")
        share = self.weights.get(fid, 1.0 / max(len(self.weights), 1))
        if d["status"] == "downloading":
            if fid != self.current:
                self.current = fid
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            part = d.get("downloaded_bytes", 0) / total if total else 0
            overall = min(self.done_share + share * part, 1.0)
            self.send("progress", value=overall * 0.97,
                      speed=d.get("speed"), eta=d.get("eta"))
        elif d["status"] == "finished":
            self.done_share = min(self.done_share + share, 1.0)
            self.send("progress", value=self.done_share * 0.97, speed=None, eta=None)

    def pp_hook(self, d):
        if d["status"] != "started":
            return
        if d.get("postprocessor") == "Merger":
            self.send("stage", text="Склеиваю видео и звук…")
        elif d.get("postprocessor") == "ExtractAudio":
            self.send("stage", text="Перегоняю в MP3…")

    def measure(self, info):
        """Доли частей (видео и звук) в общем размере — для честной полоски прогресса."""
        parts = info.get("requested_formats") or [info]
        sizes = [p.get("filesize") or p.get("filesize_approx") or 0 for p in parts]
        total = sum(sizes)
        self.weights = {p.get("format_id"): s / total if total else 1 / len(parts)
                        for p, s in zip(parts, sizes)}
        self.done_share = 0.0
        self.current = None

    def run(self):
        opts = {
            # эквивалент: -S "vcodec:h264,res:720,acodec:m4a" --merge-output-format mp4
            # res — по меньшей стороне, так что вертикальные видео тоже считаются верно
            "format": "bv*+ba/b",
            "format_sort": ["vcodec:h264", f"res:{self.height}", "acodec:m4a"],
            "merge_output_format": "mp4",
            "outtmpl": str(self.out_dir / "%(title).80s.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "progress_hooks": [self.hook],
            "postprocessor_hooks": [self.pp_hook],
        }
        if self.audio:
            # эквивалент: -f "ba/b" -x --audio-format mp3 --audio-quality 320K
            #             --embed-metadata --embed-thumbnail
            del opts["format_sort"], opts["merge_output_format"]
            opts["format"] = "ba/b"
            opts["writethumbnail"] = True
            opts["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"},
                {"key": "FFmpegMetadata", "add_metadata": True},
                {"key": "EmbedThumbnail", "already_have_thumbnail": False},
            ]
        if DENO_PATH.exists():  # в собранной программе deno свой, иначе ищется в системе
            opts["js_runtimes"] = {"deno": {"path": str(DENO_PATH)}}
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg
        try:
            self.out_dir.mkdir(parents=True, exist_ok=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                self.send("stage", text="Ищу видео по ссылке…")
                info = own = first_video(ydl.extract_info(self.url, download=False))
                if self.rick:
                    try:
                        info = first_video(ydl.extract_info(RICK_URL, download=False))
                    except Exception:   # YouTube не открылся (например, без VPN) — качаем честно
                        self.rick = False
                self.measure(info)
                if self.audio and (info.get("duration") or 0) > LONG_TRACK:
                    self.send("vibe")
                what = "звук" if self.audio else "видео"
                # название — от видео человека, чтобы рикролл не спалился раньше времени
                self.send("stage", text=f"Качаю {what}: {own.get('title', what)[:60]}")
                try:
                    result = ydl.process_ie_result(info, download=True)
                except yt_dlp.utils.DownloadError:
                    if not self.rick:
                        raise
                    self.rick = False   # Рик не скачался — человек не должен остаться ни с чем
                    self.measure(own)
                    result = ydl.process_ie_result(own, download=True)
                path = None
                for rd in (result or {}).get("requested_downloads") or []:
                    path = rd.get("filepath") or path
                if self.audio:
                    mp3 = os.path.splitext(path)[0] + ".mp3" if path else None
                    path = mp3 if mp3 and os.path.exists(mp3) else path
                else:
                    self.send("stage", text="Привожу файл в порядок…")
                    tidy_mp4(path, ffmpeg)
                if not path or not Path(path).is_file():
                    raise RuntimeError("Не нашёл готовый файл. Проверь папку загрузок.")
                self.send("done", path=path, rick=self.rick)
        except yt_dlp.utils.DownloadError as e:
            self.send("error", text=friendly_error(str(e)))
        except Exception as e:  # чтобы окно не зависло на любой ошибке
            self.send("error", text=f"{type(e).__name__}: {e}"[:160])


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Качалка")
        self.configure(fg_color=BG)
        self.resizable(False, False)

        self.events = queue.Queue()
        self.worker = None
        self.target = 0.0
        self.shown = 0.0
        self.last_path = None
        self.last_error = ""
        self.runner = self.load_gif(GIF_PATH)
        self.cat = self.load_gif(CAT_PATH)
        self.vibe = self.load_gif(VIBE_PATH)
        self.rick = self.load_gif(RICK_PATH)
        self.frames, self.delays = self.runner
        self.frame_i = 0
        self.anim_job = None

        try:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self.build_ui()
        self.prefill_from_clipboard()
        self.center()
        self.after(16, self.tick)

    def center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = max(30, (self.winfo_screenheight() - h) // 2 - 40)
        self.geometry(f"+{x}+{y}")

    # ---------- интерфейс ----------
    def build_ui(self):
        pad = 24
        wrap = ctk.CTkFrame(self, fg_color=BG)
        wrap.pack(padx=pad, pady=pad)

        ctk.CTkLabel(wrap, text="Качалка", text_color=TEXT,
                     font=ctk.CTkFont(size=24, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(wrap, text="YouTube, TikTok, VK, Instagram — видео в mp4 или звук в mp3",
                     text_color=TEXT_2, font=ctk.CTkFont(size=13)).pack(anchor="w", pady=(2, 16))

        row = ctk.CTkFrame(wrap, fg_color=BG)
        row.pack(fill="x")
        self.entry = ctk.CTkEntry(row, placeholder_text="Вставь ссылку на видео",
                                  height=40, corner_radius=6, border_width=1,
                                  fg_color=PANEL, border_color=BORDER, text_color=TEXT,
                                  placeholder_text_color=TEXT_2,
                                  font=ctk.CTkFont(size=15))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda e: self.start())
        ctk.CTkButton(row, text="Вставить", width=96, height=40, corner_radius=6,
                      fg_color=PANEL, hover_color=BORDER, border_width=1,
                      border_color=BORDER, text_color=TEXT,
                      font=ctk.CTkFont(size=15),
                      command=self.paste).pack(side="left", padx=(8, 0))

        row2 = ctk.CTkFrame(wrap, fg_color=BG)
        row2.pack(fill="x", pady=(12, 16))
        self.quality = ctk.CTkSegmentedButton(
            row2, values=QUALITIES, height=44, width=290, corner_radius=6,
            fg_color=PANEL, selected_color=BORDER, selected_hover_color=BORDER,
            unselected_color=PANEL, unselected_hover_color="#2a2236",
            text_color=TEXT, text_color_disabled=TEXT_2,
            font=ctk.CTkFont(size=15), command=self.set_quality)
        self.quality.set(QUALITY)
        self.quality.pack(side="left")
        self.btn = ctk.CTkButton(row2, text="Скачать", height=44, corner_radius=6,
                                 fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                 text_color="#ffffff", text_color_disabled="#ffffff",
                                 font=ctk.CTkFont(size=16, weight="bold"),
                                 command=self.start)
        self.btn.pack(side="left", fill="x", expand=True, padx=(8, 0))

        # область анимации: фиксированного размера, чтобы окно не прыгало
        self.stage = ctk.CTkFrame(wrap, width=GIF_W, height=GIF_H, corner_radius=6,
                                  fg_color=PANEL, border_width=1, border_color=BORDER)
        self.stage.pack()
        self.stage.pack_propagate(False)
        self.idle = ctk.CTkLabel(self.stage, text=IDLE_AUDIO if QUALITY == AUDIO else IDLE_VIDEO,
                                 text_color=TEXT_2, font=ctk.CTkFont(size=15))
        self.idle.place(relx=0.5, rely=0.5, anchor="center")
        self.gif = ctk.CTkLabel(self.stage, text="")

        self.bar = ctk.CTkProgressBar(wrap, height=8, corner_radius=4,
                                      fg_color=PANEL, progress_color=BAR)
        self.bar.set(0)
        self.bar.pack(fill="x", pady=(16, 10))

        bottom = ctk.CTkFrame(wrap, fg_color=BG)
        bottom.pack(fill="x")
        self.status = ctk.CTkLabel(bottom, text=self.folder_hint(),
                                   text_color=TEXT_2, font=ctk.CTkFont(size=15),
                                   anchor="w", justify="left", wraplength=250)
        self.status.pack(side="left", fill="x", expand=True)
        self.open_btn = ctk.CTkButton(bottom, text="Открыть папку", width=120, height=32,
                                      corner_radius=6, fg_color=PANEL, hover_color=BORDER,
                                      border_width=1, border_color=BORDER, text_color=TEXT,
                                      font=ctk.CTkFont(size=13), command=self.open_folder)
        self.open_btn.pack(side="right")
        ctk.CTkButton(bottom, text="Сменить", width=84, height=32,
                      corner_radius=6, fg_color=PANEL, hover_color=BORDER,
                      border_width=1, border_color=BORDER, text_color=TEXT,
                      font=ctk.CTkFont(size=13),
                      command=self.choose_folder).pack(side="right", padx=(0, 8))

        # обратная связь: два текстовых линка, без рамок
        talk = ctk.CTkFrame(wrap, fg_color=BG)
        talk.pack(fill="x", pady=(14, 0))
        ctk.CTkLabel(talk, text="Что-то не так или есть идея?", text_color=TEXT_2,
                     font=ctk.CTkFont(size=13)).pack(side="left")
        for text, cmd in ((FEEDBACK_MAIL, self.write_mail), ("Написать в Telegram", self.write_bot)):
            link = ctk.CTkLabel(talk, text=text, text_color=TEXT, cursor="hand2",
                                font=ctk.CTkFont(size=13, underline=True))
            link.pack(side="left", padx=(10, 0))
            link.bind("<Button-1>", lambda e, c=cmd: c())

    def write_mail(self):
        body = f"\n\n\nОшибка в Качалке: {self.last_error}" if self.last_error else ""
        webbrowser.open(f"mailto:{FEEDBACK_MAIL}?" + urllib.parse.urlencode(
            {"subject": "Качалка", "body": body}, quote_via=urllib.parse.quote))

    def write_bot(self):
        webbrowser.open(FEEDBACK_BOT)

    def load_gif(self, path):
        if not path.exists():
            return [], []
        frames, delays = [], []
        src = Image.open(path)
        for fr in ImageSequence.Iterator(src):
            img = fr.convert("RGBA")
            # вписываем в область, сохраняя пропорции
            k = min(GIF_W / img.width, GIF_H / img.height)
            size = (int(img.width * k), int(img.height * k))
            # заранее увеличиваем ×2 «по пикселям» — на Retina не будет мыла
            big = img.resize((size[0] * 2, size[1] * 2), Image.NEAREST)
            frames.append(ctk.CTkImage(light_image=big, dark_image=big, size=size))
            delays.append(max(fr.info.get("duration", 80), 20))
        return frames, delays

    # ---------- гифка ----------
    def show_gif(self, audio=False):
        self.frames, self.delays = self.cat if audio and self.cat[0] else self.runner
        if not self.frames:
            return
        self.idle.place_forget()
        self.gif.place(relx=0.5, rely=0.5, anchor="center")
        self.frame_i = 0
        self.animate()

    def hide_gif(self, idle_text):
        if self.anim_job:
            self.after_cancel(self.anim_job)
            self.anim_job = None
        self.gif.place_forget()
        self.idle.configure(text=idle_text)
        self.idle.place(relx=0.5, rely=0.5, anchor="center")

    def animate(self):
        self.gif.configure(image=self.frames[self.frame_i])
        delay = self.delays[self.frame_i]
        self.frame_i = (self.frame_i + 1) % len(self.frames)
        self.anim_job = self.after(delay, self.animate)

    # ---------- действия ----------
    def paste(self):
        try:
            text = self.clipboard_get().strip()
        except Exception:
            return
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def prefill_from_clipboard(self):
        try:
            text = self.clipboard_get().strip()
        except Exception:
            return
        if text.startswith("http") and "\n" not in text:
            self.entry.insert(0, text)

    def folder_hint(self):
        home = str(Path.home())
        p = str(OUT_DIR)
        short = "~" + p[len(home):] if p.startswith(home) else p
        return f"Сохраняю в {short}"

    def choose_folder(self):
        global OUT_DIR
        if self.worker and self.worker.is_alive():
            return
        picked = filedialog.askdirectory(initialdir=str(OUT_DIR), title="Куда сохранять видео")
        if picked:
            OUT_DIR = Path(picked)
            save_config(out_dir=str(OUT_DIR))
            self.last_path = None
            self.set_status(self.folder_hint())

    def open_folder(self):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        has_file = self.last_path and os.path.exists(self.last_path)
        if IS_WIN:
            if has_file:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_path)])
            else:
                os.startfile(OUT_DIR)
        elif IS_MAC:
            subprocess.run(["open", "-R", self.last_path] if has_file else ["open", str(OUT_DIR)])
        else:
            subprocess.run(["xdg-open", str(OUT_DIR)])

    def set_quality(self, value):
        save_config(quality=value)
        if self.idle.cget("text") in (IDLE_VIDEO, IDLE_AUDIO):
            self.idle.configure(text=IDLE_AUDIO if value == AUDIO else IDLE_VIDEO)

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        url = self.entry.get().strip()
        if not url.startswith("http"):
            self.set_status("Нужна ссылка, которая начинается с http", ERR)
            return
        self.target = self.shown = 0.0
        self.bar.set(0)
        self.btn.configure(state="disabled", text="Качаю…")
        self.quality.configure(state="disabled")
        self.set_status("Начинаю…", TEXT)
        self.show_gif(audio=self.quality.get() == AUDIO)
        self.worker = Downloader(url, self.events, self.quality.get(), rick=self.roll_rickroll())
        self.worker.start()

    def roll_rickroll(self):
        """Первое скачивание — Рик, у всех. Кому в рулетке 1.3.0 не выпало — получит сейчас."""
        if load_config().get("rickroll"):
            return False
        save_config(rickroll=True)
        return True

    def set_status(self, text, color=TEXT_2):
        self.status.configure(text=text, text_color=color)

    def finish(self):
        self.btn.configure(state="normal", text="Скачать")
        self.quality.configure(state="normal")

    # ---------- цикл окна: события из потока + плавный прогресс ----------
    def tick(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "vibe" and self.vibe[0]:
                    self.frames, self.delays = self.vibe
                    self.frame_i = 0
                elif kind == "stage":
                    self.stage_text = data["text"]
                    self.set_status(data["text"], TEXT)
                elif kind == "progress":
                    self.target = max(self.target, data["value"])
                    bits = [f"{int(self.target / 0.97 * 100)}%"]
                    if data.get("speed"):
                        bits.append(fmt_speed(data["speed"]))
                    if data.get("eta"):
                        bits.append(f"осталось {fmt_time(data['eta'])}")
                    self.set_status(" · ".join(bits), TEXT)
                elif kind == "done" and data.get("rick") and self.rick[0]:
                    self.target = 1.0
                    self.last_path = data.get("path")
                    self.frames, self.delays = self.rick   # вместо «Готово» танцует Рик
                    self.frame_i = 0
                    self.set_status(RICKROLLED, OK)
                    self.finish()
                    count_rickroll()
                elif kind == "done":
                    self.target = 1.0
                    self.last_path = data.get("path")
                    name = Path(self.last_path).name if self.last_path else "видео"
                    self.set_status(f"Готово: {name}", OK)
                    self.hide_gif("Готово ✓\nМожно качать следующее")
                    self.finish()
                elif kind == "error":
                    self.target = self.shown = 0.0
                    self.bar.set(0)
                    self.set_status(data["text"], ERR)
                    self.last_error = data["text"]
                    self.hide_gif("Не получилось скачать.\nЧто случилось — написано ниже")
                    self.finish()
        except queue.Empty:
            pass

        if abs(self.target - self.shown) > 0.001:
            self.shown += (self.target - self.shown) * 0.12
            self.bar.set(self.shown)
        self.after(16, self.tick)


class Desktop:
    """Состояние одного окна. Загрузчик и настройки общие с классическим окном."""

    def __init__(self, initial_url=""):
        from library import Library
        self.library = Library(OUT_DIR, find_ffmpeg())
        self.initial_url = initial_url
        self.events = queue.Queue()
        self.lock = threading.Lock()
        self.last_path = None
        self.last_error = ""
        self.busy = False
        self.window = None

    def files(self):
        path = self.library.folder
        label = f"~/{path.relative_to(Path.home())}" if path.is_relative_to(Path.home()) else str(path)
        if IS_MAC:
            label = label.replace("~/Desktop/", "~/Рабочий стол/", 1)
        try:
            self.library.folder.mkdir(parents=True, exist_ok=True)
            return {"items": self.library.scan(self.last_path), "folder": label}
        except OSError:
            return {"items": [], "folder": label,
                    "warning": "Не могу прочитать папку. Выбери другую."}

    def choose(self):
        import webview
        if self.busy:
            return {"error": "Дождись конца загрузки и смени папку."}
        picked = self.window.create_file_dialog(webview.FileDialog.FOLDER,
                                                directory=str(self.library.folder))
        if picked:
            self.library.folder = Path(picked[0])
            self.last_path = None
            save_config(out_dir=str(self.library.folder))
        return {**self.files(), "changed": bool(picked)}

    def reveal(self, key):
        folder = self.library.folder
        path = self.library.resolve(key) if key else None
        if IS_WIN:
            if path:
                subprocess.Popen(["explorer", "/select,", str(path)])
            else:
                os.startfile(folder)
        elif IS_MAC:
            subprocess.Popen(["open", "-R", str(path)] if path else ["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])
        return {}

    def start(self, data):
        if self.busy:
            return {"error": "Ссылка уже скачивается."}
        url, quality = data["url"].strip(), data["quality"]
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or quality not in QUALITIES:
            return {"error": "Нужна ссылка на видео, которая начинается с https://"}
        self.library.folder.mkdir(parents=True, exist_ok=True)
        rick = not load_config().get("rickroll")
        save_config(quality=quality, rickroll=True)
        worker = Downloader(url, self.events, quality, rick, out_dir=self.library.folder)
        worker.start()
        self.busy = True
        return {}

    def progress(self):
        updates = []
        while not self.events.empty():
            kind, info = self.events.get_nowait()
            if kind == "done":
                self.busy = False
                path = Path(info["path"])
                self.last_path = path
                info = {**self.files(), "name": path.name, "rick": info.get("rick", False)}
                if info["rick"]:
                    count_rickroll()
            elif kind == "error":
                self.busy = False
                self.last_error = info["text"]
            if kind == "progress" and updates and updates[-1][0] == "progress":
                updates.pop()
            updates.append((kind, info))
        return {"updates": updates}

    def command(self, data):
        action = data.get("action")
        with self.lock:
            if action == "init":
                url, self.initial_url = self.initial_url, ""
                cfg = load_config()
                quality = cfg.get("quality")
                return {**self.files(), "quality": quality if quality in QUALITIES else QUALITY,
                        "motion": cfg.get("motion", True), "busy": self.busy,
                        "link": url or clipboard_url(), "autoStart": bool(url)}
            if action == "files":
                return self.files()
            if action == "choose":
                return self.choose()
            if action == "reveal":
                return self.reveal(data.get("id"))
            if action == "start":
                return self.start(data)
            if action == "progress":
                return self.progress()
            if action == "clipboard":
                return {"link": clipboard_url()}
            if action == "settings":
                values = {k: data[k] for k, options in (("quality", QUALITIES), ("motion", (True, False)))
                          if data.get(k) in options}
                save_config(**values)
                return {}
            if action == "mail":
                App.write_mail(self)
                return {}
            if action == "telegram":
                webbrowser.open(FEEDBACK_BOT)
                return {}
        raise ValueError


def clipboard_url():
    """В окно попадает только HTTP(S)-ссылка. Остальное содержимое буфера не передаём."""
    import re
    try:
        if IS_MAC:
            from AppKit import NSPasteboard, NSPasteboardTypeString
            text = NSPasteboard.generalPasteboard().stringForType_(NSPasteboardTypeString)
        elif IS_WIN:
            import ctypes
            from ctypes import wintypes
            user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
            user.GetClipboardData.restype = wintypes.HANDLE
            kernel.GlobalLock.argtypes = [wintypes.HANDLE]
            kernel.GlobalLock.restype = ctypes.c_void_p
            kernel.GlobalUnlock.argtypes = [wintypes.HANDLE]
            if not user.OpenClipboard(None):
                return ""
            try:
                handle = user.GetClipboardData(13)  # CF_UNICODETEXT
                pointer = kernel.GlobalLock(handle) if handle else None
                if not pointer:
                    return ""
                try:
                    text = ctypes.wstring_at(pointer)
                finally:
                    kernel.GlobalUnlock(handle)
            finally:
                user.CloseClipboard()
        else:
            return ""
        match = re.search(r"https?://[^\s<>]+", str(text or ""))
        return match[0] if match else ""
    except Exception:
        return ""


def run_desktop(initial_url=""):
    import webview
    from library import LocalServer
    if IS_WIN:
        # MSHTML не умеет воспроизводить современную страницу приложения.
        # На компьютере без WebView2 оставляем прежнее рабочее окно.
        try:
            from webview.platforms import winforms
            if winforms.renderer != "edgechromium":
                raise ImportError("Нужен WebView2")
        except Exception as exc:
            raise ImportError("WebView2 недоступен") from exc
    api = Desktop(initial_url)
    webview.settings["ALLOW_FILE_URLS"] = False
    color = "#191422"
    with LocalServer(api, APP_DIR) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            api.window = webview.create_window("Качалка", server.url, width=528, height=588,
                                               min_size=(360, 500), background_color=color)
            webview.start()
        except webview.WebViewException as exc:
            raise ImportError("Не удалось открыть интерфейс") from exc
        finally:
            server.shutdown()


def run_classic(initial_url=""):
    app = App()
    if initial_url:
        app.entry.delete(0, "end")
        app.entry.insert(0, initial_url)
        app.after(400, app.start)
    app.mainloop()


if __name__ == "__main__":
    link = next((arg for arg in sys.argv[1:] if arg.startswith(("http://", "https://"))), "")
    if "--classic" in sys.argv or not (IS_MAC or IS_WIN):
        run_classic(link)
    else:
        try:
            run_desktop(link)
        except (ImportError, OSError) as exc:
            print("Новое окно недоступно:", exc, file=sys.stderr)
            run_classic(link)
