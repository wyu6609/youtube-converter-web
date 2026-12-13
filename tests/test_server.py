import json
import os
import shutil
import subprocess
import unittest
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

import server as app

VIDEO = "BaW_jenozKc"
WATCH_URL = f"https://www.youtube.com/watch?v={VIDEO}"
HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


class LinkTests(unittest.TestCase):
    def test_supported_links(self):
        for url in (
            WATCH_URL,
            f"https://youtu.be/{VIDEO}?si=example",
            f"https://m.youtube.com/shorts/{VIDEO}",
            f"https://music.youtube.com/watch?v={VIDEO}",
            f"https://www.youtube.com/live/{VIDEO}",
            f"https://www.youtube.com/embed/{VIDEO}",
        ):
            with self.subTest(url=url):
                self.assertEqual(app.youtube_id(url), VIDEO)

    def test_rejects_invalid_link_shapes(self):
        for url in (
            "", None, "https://127.0.0.1", f"https://youtube.com.example/watch?v={VIDEO}",
            f"https://youtube.com:8000/watch?v={VIDEO}", f"https://user@youtube.com/watch?v={VIDEO}",
            "https://www.youtube.com/playlist?list=123", f"{WATCH_URL}&v={VIDEO}",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                app.youtube_id(url)


class CommandTests(unittest.TestCase):
    def test_reports_youtube_sign_in_requirement(self):
        result = subprocess.CompletedProcess([], 1, stderr="ERROR: Sign in to confirm you’re not a bot.")
        with patch("server.subprocess.run", return_value=result):
            with self.assertRaisesRegex(app.ConversionError, "YouTube requested sign-in"):
                app.run(["yt-dlp"], cwd=Path("."), timeout=10, message="Download failed.")


    def test_unavailable_video(self):
        result = subprocess.CompletedProcess([], 1, stderr="ERROR: This video is unavailable")
        with patch("server.subprocess.run", return_value=result):
            with self.assertRaisesRegex(app.ConversionError, "video is unavailable"):
                app.run(["yt-dlp"], cwd=Path("."), timeout=10, message="Download failed.")


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def request(self, method, path, payload=None, **headers):
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)) as connection:
            body = json.dumps(payload) if payload is not None else None
            connection.request(method, path, body, {"Content-Type": "application/json", **headers})
            response = connection.getresponse()
            return response.status, response.headers, response.read()

    def test_page_and_static_assets(self):
        for path, content in (("/", b"YouTube converter"), ("/style.css", b".converter"), ("/app.js", b"/api/convert")):
            with self.subTest(path=path):
                status, _, body = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content, body)

    def test_validation_and_origin(self):
        payload = {"url": WATCH_URL, "format": "mp4"}
        with patch("server.convert") as convert:
            for invalid in ({"url": "https://example.com", "format": "mp4"}, {**payload, "format": []}):
                with self.subTest(payload=invalid):
                    self.assertEqual(self.request("POST", "/api/convert", invalid)[0], 400)
            self.assertEqual(self.request("POST", "/api/convert", payload, Origin="https://example.com")[0], 403)
            convert.assert_not_called()

    def test_cross_origin_access(self):
        payload = {"url": WATCH_URL, "format": "mp3"}
        for origin in ("https://bad.example", "null", app.PAGES_ORIGIN + ".example.com"):
            self.assertEqual(self.request("OPTIONS", "/api/convert", Origin=origin)[0], 403)
        status, headers, _ = self.request("OPTIONS", "/api/convert", Origin=app.PAGES_ORIGIN)
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], app.PAGES_ORIGIN)
        status, headers, _ = self.request("POST", "/api/convert", {}, Origin=app.PAGES_ORIGIN)
        self.assertEqual(status, 400)
        self.assertEqual(headers["Access-Control-Allow-Origin"], app.PAGES_ORIGIN)
        self.assertEqual(self.request("GET", "/server.py")[0], 404)
        self.assertEqual(self.request("POST", "/api/convert", payload, Host="example.org")[0], 403)

    def assert_download(self, target, expected=None):
        status, headers, body = self.request("POST", "/api/convert", {"url": WATCH_URL, "format": target})
        self.assertEqual(status, 200, body[:200])
        self.assertEqual(headers["Content-Type"], app.FORMATS[target])
        self.assertEqual(headers["Content-Disposition"], f'attachment; filename="youtube-{VIDEO}.{target}"')
        self.assertEqual(int(headers["Content-Length"]), len(body))
        self.assertTrue(body)
        if expected is not None:
            self.assertEqual(body, expected)
        return body

    def test_responses_and_temporary_file_cleanup(self):
        folders = []

        def fake_conversion(video, target, folder):
            self.assertEqual(video, VIDEO)
            folders.append(folder)
            output = folder / f"download.{target}"
            output.write_bytes(b"fixture")
            return output

        with patch("server.convert", side_effect=fake_conversion):
            for target in app.FORMATS:
                self.assert_download(target, b"fixture")
                with app.CONVERSION_SLOT:
                    self.assertFalse(folders[-1].exists())

    def test_conversion_failure_releases_slot(self):
        with patch("server.convert", side_effect=app.ConversionError("Video unavailable.")) as convert:
            for _ in range(2):
                status, _, body = self.request("POST", "/api/convert", {"url": WATCH_URL, "format": "mp4"})
                self.assertEqual(status, 422)
                self.assertEqual(json.loads(body)["error"], "Video unavailable.")
                with app.CONVERSION_SLOT:
                    pass
            self.assertEqual(convert.call_count, 2)

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg and FFprobe are required")
    def test_encodes_and_delivers_real_media(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            fixture = folder / "source.mkv"
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                    "-i", "testsrc2=size=160x90:rate=24", "-f", "lavfi",
                    "-i", "sine=frequency=440:sample_rate=48000", "-t", "1",
                    "-c:v", "ffv1", "-c:a", "pcm_s16le", str(fixture),
                ],
                check=True, timeout=15,
            )
            with patch("server.download", return_value=fixture):
                for target, codecs in (("mp4", {"h264", "aac"}), ("mp3", {"mp3"})):
                    with self.subTest(target=target):
                        downloaded = folder / f"received.{target}"
                        downloaded.write_bytes(self.assert_download(target))
                        probe = subprocess.check_output(
                            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(downloaded)],
                            timeout=10,
                        )
                        self.assertEqual({stream["codec_name"] for stream in json.loads(probe)["streams"]}, codecs)
                    with app.CONVERSION_SLOT:
                        pass


class LiveTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("CUTWAVE_SMOKE_URL"), "Provide a permitted YouTube URL to test live")
    def test_can_fetch_and_encode_youtube_video(self):
        video = app.youtube_id(os.environ["CUTWAVE_SMOKE_URL"])
        for target in app.FORMATS:
            with self.subTest(target=target), TemporaryDirectory() as temp:
                output = app.convert(video, target, Path(temp))
                subprocess.run(["ffprobe", "-v", "error", str(output)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
