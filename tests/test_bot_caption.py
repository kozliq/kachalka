import os
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

with patch.dict(os.environ, {"KACHALKA_BOT_TOKEN": "test", "KACHALKA_TG_API": "http://127.0.0.1:1"}):
    from phone import bot


class SendFileTests(unittest.TestCase):
    def setUp(self):
        self.status = Mock()
        self.url = "https://example.org/video"
        self.job = {"id": "abc123", "title": "Выпуск #42", "size": 42}
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.multiple(bot, bot_name="test_bot", job_urls={}, quiet=Mock()))
        self.tg = stack.enter_context(patch.object(bot, "tg"))
        self.urlopen = stack.enter_context(patch("urllib.request.urlopen"))
        self.urlopen.return_value.read.return_value = b"media"

    def send(self, **fields):
        bot.send_file(1, self.status, 2, self.url, {**self.job, **fields})
        return self.tg.call_args.kwargs

    def test_video_keeps_search_terms_and_mp3_button(self):
        params = self.send(title="  Выпуск   #42\n<b>Кот & пёс</b> 🐾 #cat  ")
        self.assertEqual(self.tg.call_args.args, ("sendVideo",))
        self.assertEqual(params["caption"], "Выпуск #42 <b>Кот & пёс</b> 🐾 #cat\n\n@test_bot")
        self.assertNotIn("parse_mode", params)
        self.assertEqual(
            params["reply_markup"]["inline_keyboard"],
            [[{"text": "♪ Только звук — MP3", "callback_data": "mp3:abc123"}]],
        )
        self.assertEqual(bot.job_urls["abc123"], self.url)
        self.status.drop.assert_called_once_with()

    def test_missing_or_blank_title_keeps_signature(self):
        del self.job["title"]
        for fields in ({}, {"title": None}, {"title": ""}, {"title": " \t\r\n "}):
            with self.subTest(fields=fields):
                self.assertEqual(self.send(**fields)["caption"], "@test_bot")

    def test_unknown_bot_name(self):
        with patch.object(bot, "bot_name", ""):
            self.assertEqual(self.send()["caption"], "Выпуск #42")
            self.assertIsNone(self.send(title=None)["caption"])

    def test_caption_limit_reserves_space_for_signature(self):
        suffix = "\n\n@test_bot"
        title = "🎥" * (1024 - len(suffix))
        self.assertEqual(self.send(title=title)["caption"], title + suffix)
        self.assertEqual(self.send(title=title + "!")["caption"], title[:-1] + "…" + suffix)

    def test_limit_without_signature(self):
        with patch.object(bot, "bot_name", ""):
            self.assertEqual(self.send(title="я" * 1025)["caption"], "я" * 1023 + "…")

    def test_audio_keeps_signature_only(self):
        params = self.send(audio=True)
        self.assertEqual(self.tg.call_args.args, ("sendAudio",))
        self.assertEqual(params["caption"], "@test_bot")
        self.assertNotIn("reply_markup", params)

    def test_oversized_video_uses_link_without_fetching_file(self):
        params = self.send(size=bot.TG_MAX + 1)
        self.urlopen.assert_not_called()
        self.assertEqual(self.tg.call_args.args, ("sendMessage",))
        button = params["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["url"], f"{bot.PUBLIC}/api/jobs/abc123/file")

    def test_telegram_413_falls_back_to_link(self):
        self.tg.side_effect = [bot.TgError("Too large", 413), None]
        params = self.send()
        self.assertEqual([c.args[0] for c in self.tg.call_args_list], ["sendVideo", "sendMessage"])
        button = params["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["url"], f"{bot.PUBLIC}/api/jobs/abc123/file")

    def test_control_characters_and_non_text_metadata(self):
        self.assertEqual(self.send(title="A\x00B\ud800C")["caption"], "A B C\n\n@test_bot")
        self.assertEqual(self.send(title={"bad": "value"})["caption"], "@test_bot")

    def test_file_and_reply_at_exact_limit(self):
        p = self.send(size=bot.TG_MAX, width=480, height=854, duration=12)
        self.assertEqual(p["files"]["video"], ("Качалка.mp4", b"media", "video/mp4"))
        self.assertEqual((p["width"], p["height"], p["duration"]), (480, 854, 12))
        self.assertTrue(p["supports_streaming"])
        self.assertTrue(p["once"])
        self.assertEqual(p["reply_parameters"], {"message_id": 2, "allow_sending_without_reply": True})

    def test_media_fetch_failure_does_not_send_video(self):
        self.urlopen.side_effect = TimeoutError()
        with self.assertRaisesRegex(RuntimeError, "Файл потерялся"):
            self.send()
        self.tg.assert_not_called()

    def test_telegram_failure(self):
        self.tg.side_effect = bot.TgError("Bad request", 400)
        with self.assertRaisesRegex(RuntimeError, "Telegram не принял файл"):
            self.send()

    def click_mp3(self, data):
        self.assertLessEqual(len(data.encode()), 64)
        self.assertTrue(data.startswith("mp3:"))
        q = {
            "id": "q",
            "data": data,
            "from": {"id": 8},
            "message": {"chat": {"id": 1, "type": "private"}, "message_id": 9},
        }
        with patch.object(bot, "enqueue", return_value=None) as enqueue:
            bot.on_button(q)
            enqueue.assert_called_once_with(1, True, 9, self.url, True, 8, react=False)
            bot.quiet.assert_called_with(
                "answerCallbackQuery", callback_query_id="q", text="Качаю звук", show_alert=False
            )

    def test_mp3_fresh_and_expired(self):
        self.click_mp3(self.send()["reply_markup"]["inline_keyboard"][0][0]["callback_data"])
        with patch.object(bot, "enqueue") as enqueue:
            bot.on_button({"id": "q", "data": "mp3:expired", "message": {"message_id": 2}})
            enqueue.assert_not_called()
            self.assertIn("устарела", bot.quiet.call_args.kwargs["text"])

    def test_interrupted_response_never_reaches_telegram(self):
        self.urlopen.return_value.headers = {"Content-Length": "50"}
        with self.assertRaisesRegex(RuntimeError, "Файл потерялся"):
            self.send()
        self.tg.assert_not_called()
        self.urlopen.return_value.close.assert_called_once()

    def test_empty_file_is_not_sent(self):
        self.urlopen.return_value.read.return_value = b""
        with self.assertRaisesRegex(RuntimeError, "Файл потерялся"):
            self.send()
        self.tg.assert_not_called()

    def test_underreported_size_uses_link(self):
        with patch.object(bot, "TG_MAX", 4):
            self.send(size=3)
        self.urlopen.return_value.read.assert_called_once_with(5)
        self.assertEqual(self.tg.call_args.args, ("sendMessage",))

    def test_mp3_from_reply_when_cache_is_empty(self):
        msg = {"chat": {"id": 1, "type": "private"}, "message_id": 9, "reply_to_message": {"text": self.url}}
        q = {"id": "q", "data": "mp3:old", "from": {"id": 8}, "message": msg}
        with patch.object(bot, "enqueue", return_value=None) as enqueue:
            bot.on_button(q)
            enqueue.assert_called_once_with(1, True, 9, self.url, True, 8, react=False)


class TransportTests(unittest.TestCase):
    """Проверяем реальное HTTP-тело бота. Все адреса и данные тестовые."""

    def setUp(self):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        from pathlib import Path

        self.clip = clip = (
            Path(__file__).resolve().parents[1] / "phone" / "bot-hello-winter.mp4"
        ).read_bytes()
        self.messages = messages = []
        self.responses = responses = []
        self.job = job = dict(
            id="cafe00000001",
            key="test:video",
            state="done",
            title="Снег <и> лес #7 🎄",
            name="Лес.mp4",
            size=len(clip),
        )

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, data, status=200):
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self.answer(clip if self.path.endswith("/file") else json.dumps(job).encode())

            def do_POST(self):
                data = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/api/jobs":
                    return self.answer(json.dumps(job).encode())
                method = self.path.rsplit("/", 1)[1]
                messages.append((method, self.headers["Content-Type"], data))
                if responses:
                    code, response = responses.pop(0)
                    return self.answer(json.dumps(response).encode(), code)
                result = {"message_id": 8, "video": {"file_id": "video-id"}}
                self.answer(json.dumps({"ok": True, "result": result}).encode())

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        host = f"http://127.0.0.1:{server.server_port}"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(
            patch.multiple(
                bot,
                LOCAL=host,
                TG_API=host,
                TOKEN="fake",
                bot_name="test_bot",
                job_urls={},
                people={},
                anim_ids={},
            )
        )

    def test_wire_format(self):
        import json
        from email import policy
        from email.parser import BytesParser

        url = "https://example.org/v"
        bot.download(1, True, 2, url, False, 8)
        sends = [m for m in self.messages if m[0] == "sendVideo"]
        self.assertEqual(len(sends), 1)
        _, content, body = sends[0]
        msg = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + content.encode() + b"\r\n\r\n" + body
        )
        parts = {
            p.get_param("name", header="content-disposition"): p.get_payload(decode=True)
            for p in msg.iter_parts()
        }
        self.assertEqual(parts.pop("video"), self.clip)
        self.assertEqual(parts["caption"].decode(), self.job["title"] + "\n\n@test_bot")
        self.assertNotIn("parse_mode", parts)
        self.assertTrue(json.loads(parts["supports_streaming"]))
        keyboard = json.loads(parts["reply_markup"])
        self.assertEqual(keyboard["inline_keyboard"][0][0]["callback_data"], "mp3:" + self.job["id"])
        self.assertEqual(sum(m[0] == "deleteMessage" for m in self.messages), 1)

    def test_http_429_honors_retry_after(self):
        self.responses.append((429, {"ok": False, "parameters": {"retry_after": 2}}))
        with patch.object(bot.time, "sleep") as sleep:
            bot.tg("sendVideo", video="id", once=True)
            sleep.assert_called_once_with(3)
        self.assertEqual(len(self.messages), 2)

    def test_http_413_falls_back_to_link(self):
        import json

        self.responses.append((413, {"ok": False, "description": "Too large"}))
        with patch.object(bot, "quiet"):
            bot.send_file(1, Mock(), 2, "https://example.org/v", self.job)
        self.assertEqual([r[0] for r in self.messages], ["sendVideo", "sendMessage"])
        fallback = json.loads(self.messages[1][2])
        self.assertIn("не принял", fallback["text"])
        self.assertEqual(
            fallback["reply_markup"]["inline_keyboard"][0][0]["url"],
            f"{bot.PUBLIC}/api/jobs/{self.job['id']}/file",
        )

    def test_never_retry_uncertain_upload(self):
        with patch.object(bot.urllib.request, "urlopen", side_effect=TimeoutError()) as send:
            with self.assertRaises(bot.TgError):
                bot.tg("sendVideo", video="id", once=True)
            send.assert_called_once()
