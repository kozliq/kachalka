import datetime
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_bot_caption import bot


class WinterTests(unittest.TestCase):
    def test_calendar(self):
        for month, day, enabled in (
            (11, 30, False),
            (12, 1, True),
            (12, 31, True),
            (1, 1, True),
            (1, 14, True),
            (1, 15, False),
            (10, 31, False),
        ):
            self.assertEqual(bot.winter(datetime.date(2026, month, day)), enabled)

    def test_animation_and_cache_by_file(self):
        with (
            patch.object(bot, "tg", return_value={"animation": {"file_id": "id"}}) as tg,
            patch.object(bot, "winter", return_value=True),
            patch.object(bot, "anim_ids", {}),
        ):
            for audio in (True, False):
                bot.send_animation(1, audio, "test")
                name, data, kind = tg.call_args.kwargs["files"]["animation"]
                self.assertEqual(name, bot.WINTER[audio].name)
                self.assertEqual(kind, "video/mp4")
                self.assertEqual(data[4:8], b"ftyp")
                bot.send_animation(1, audio, "test")
                self.assertEqual(tg.call_args.kwargs["animation"], "id")

    def test_missing_optional_file(self):
        with (
            patch.object(bot, "tg", return_value={"animation": {}}) as tg,
            patch.multiple(bot, WINTER={False: Path("absent.mp4")}, anim_ids={}),
            patch.object(bot, "winter", return_value=True),
        ):
            bot.send_animation(1, False, "test")
            self.assertEqual(tg.call_args.kwargs["files"]["animation"][0], "bot-video.mp4")

    def test_greeting_has_its_own_animation(self):
        with (
            patch.object(bot, "tg", return_value={"animation": {"file_id": "welcome"}}) as tg,
            patch.object(bot, "winter", return_value=True),
            patch.object(bot, "anim_ids", {}),
        ):
            bot.send_animation(1, False, "Привет!", greeting=True)
            self.assertEqual(tg.call_args.kwargs["files"]["animation"][0], "bot-hello-winter.mp4")
            bot.send_animation(1, False, "Качаю")
            self.assertEqual(tg.call_args.kwargs["files"]["animation"][0], "bot-video-winter.mp4")

    def test_greeting_fits(self):
        with (
            patch.object(bot, "send_animation") as animation,
            patch.object(bot, "fresh", return_value=True),
        ):
            bot.on_message({"chat": {"id": 1, "type": "private"}, "text": "/start"})
            self.assertLessEqual(len(animation.call_args.args[2]), 1024)
            self.assertTrue(animation.call_args.kwargs["greeting"])
