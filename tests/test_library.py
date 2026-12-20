"""Медиатека, локальная страница и запросы плеера. Нужна только стандартная библиотека."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import Mock, patch

from library import Library, LocalServer, byte_range

ROOT = Path(__file__).resolve().parents[1]


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "Видео"
        self.folder.mkdir()
        self.movie = self.folder / "Пёс #42 & ёлка.MP4"
        self.movie.write_bytes(b"0123456789")
        self.lib = Library(self.folder, None)

    def test_only_complete_media(self):
        for name in (".hidden.mp4", "x.tidy.mp4", "x.part.mp3", "x.mp4.part", "x.f135.mp4", "x.jpg", "x.txt"):
            (self.folder / name).write_bytes(b"hidden")
        (self.folder / "empty.mp4").touch()
        (self.folder / "folder.mp3").mkdir()
        (self.folder / "музыка.mp3").write_bytes(b"song")
        movie, song = self.lib.scan(self.movie)
        self.assertEqual(movie["title"], "Пёс #42 & ёлка")
        self.assertTrue(movie["latest"])
        self.assertFalse(movie["audio"])
        self.assertTrue(song["audio"])
        self.assertNotIn(str(self.root), json.dumps(movie, ensure_ascii=False))
        self.assertEqual(self.lib.resolve(movie["id"]), self.movie)

    def test_symlinks_are_excluded(self):
        other = self.root / "outside.mp4"
        other.write_bytes(b"outside")
        try:
            (self.folder / "link.mp4").symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("У системы нет разрешения на создание симлинков")
        [movie] = self.lib.scan()
        self.movie.unlink()
        self.movie.symlink_to(other)
        with self.assertRaises(FileNotFoundError):
            self.lib.resolve(movie["id"])

    def test_replaced_file_and_changed_folder_invalidate_links(self):
        [old] = self.lib.scan()
        self.movie.write_bytes(b"new")
        with self.assertRaises(FileNotFoundError):
            self.lib.resolve(old["id"])
        [movie] = self.lib.scan()
        self.lib.folder = self.root
        with self.assertRaises(FileNotFoundError):
            self.lib.resolve(movie["id"])

    def test_no_ffmpeg_or_failed_thumbnail_still_allows_playback(self):
        [movie] = self.lib.scan()
        self.assertEqual(self.lib.cover(movie["id"]), b"")
        self.lib.cover.cache_clear()
        self.lib.ffmpeg = "ffmpeg"
        with patch("library.subprocess.run", side_effect=OSError):
            self.assertEqual(self.lib.cover(movie["id"]), b"")
        self.assertEqual(self.lib.resolve(movie["id"]), self.movie)

    def test_ranges(self):
        for value, expected in (
            (None, (0, 9)),
            ("bytes=-3", (7, 9)),
            ("bytes=4-", (4, 9)),
            ("bytes=0-1", (0, 1)),
            ("bytes=3-20", (3, 9)),
            ("bytes=-50", (0, 9)),
        ):
            self.assertEqual(byte_range(value, 10), expected)
        for value in ("bytes=10-", "bytes=-0", "bytes=-", "bytes=4-3", "bytes=0-3,5-9", "other=4-7"):
            with self.assertRaises(ValueError):
                byte_range(value, 10)


class WindowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "Лето.mp4"
        self.file.write_bytes(b"0123456789")
        self.app = Mock(library=Library(self.file.parent, None))
        self.app.command.return_value = {"ok": True}
        [self.item] = self.app.library.scan()
        with patch("socket.getfqdn", side_effect=AssertionError("Запуск не требует DNS")):
            self.server = srv = LocalServer(self.app, ROOT)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def request(self, path, method="GET", body=None, **headers):
        conn = HTTPConnection(self.server.host, timeout=4)
        self.addCleanup(conn.close)
        conn.request(
            method,
            self.server.prefix + path if not path.startswith("/") else path,
            body=body,
            headers=headers,
        )
        with conn.getresponse() as r:
            return r.status, r.headers, r.read()

    def test_browser_player_can_seek(self):
        path = self.item["src"]
        code, h, body = self.request(path, "HEAD")
        self.assertEqual((code, h["Content-Length"], h["Accept-Ranges"], body), (200, "10", "bytes", b""))
        code, h, body = self.request(path, Range="bytes=2-5")
        self.assertEqual(
            (code, h["Content-Type"], h["Content-Range"], body), (206, "video/mp4", "bytes 2-5/10", b"2345")
        )
        self.assertEqual(self.request(path, Range="bytes=-3")[2], b"789")
        code, h, body = self.request(path, Range="bytes=10-")
        self.assertEqual((code, h["Content-Range"], body), (416, "bytes */10", b""))
        self.assertEqual(self.request(self.item["cover"])[0], 204)
        self.file.unlink()
        self.assertEqual(self.request(path)[0], 404)

    def test_window_assets_and_boundaries(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        for path in ("", "common.js", "desktop.js", "skin.css", "winter/santa.gif", "winter/valley.png"):
            code, h, body = self.request(path)
            self.assertEqual(code, 200, path)
            self.assertTrue(body)
            self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"])
        for path in ("/", "../main.py", "main.py", "media/movie.mp4", "media/" + "b" * 32):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request(self.item["src"], Host="example.org")[0], 404)

    def test_commands_require_same_origin_and_json(self):
        h = {"Content-Type": "application/json"}
        content = '{"action":"files"}'
        for headers in ({}, h, {"Origin": self.server.origin}, {**h, "Origin": "http://example.org"}):
            self.assertEqual(self.request("api", "POST", content, **headers)[0], 403)
        h["Origin"] = self.server.origin
        self.assertEqual(self.request("api", "POST", "[]", **h)[0], 400)
        self.assertEqual(self.request("api", "POST", " " * 32769, **h)[0], 413)
        self.app.command.assert_not_called()
        code, _, body = self.request("api", "POST", content, **h)
        self.assertEqual((code, json.loads(body)), (200, {"ok": True}))
        self.app.command.assert_called_once_with({"action": "files"})
