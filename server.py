import argparse
import webbrowser
import json
import re
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from urllib.parse import parse_qs, urlsplit

PUBLIC = Path(__file__).resolve().parent
PAGES_ORIGIN = "https://wyu6609.github.io"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
MAX_OUTPUT = 150 * 1024 * 1024
FORMATS = {"mp4": "video/mp4", "mp3": "audio/mpeg"}
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
    "/link.js": ("link.js", "text/javascript; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
CONVERSION_SLOT = BoundedSemaphore(1)


class ConversionError(Exception):
    pass


def youtube_id(link):
    if not isinstance(link, str):
        raise ValueError("Paste a YouTube video link.")
    try:
        url = urlsplit(link.strip())
        if (
            url.scheme not in {"https", "http"}
            or url.username is not None
            or url.password is not None
            or url.port is not None
        ):
            raise ValueError()
    except ValueError:
        raise ValueError("Paste a valid YouTube video link.") from None

    parts = url.path.strip("/").split("/")
    video = ""
    if url.hostname == "youtu.be" and len(parts) == 1:
        video = parts[0]
    elif url.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parts == ["watch"]:
            values = parse_qs(url.query).get("v", [])
            if len(values) == 1:
                video = values[0]
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            video = parts[1]
    if not VIDEO_ID.fullmatch(video):
        raise ValueError("Paste a YouTube link to a single video or Short.")
    return video


def run(command, *, cwd, timeout, message):
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ConversionError("Conversion timed out. Try a shorter video.") from error
    except FileNotFoundError as error:
        raise ConversionError("A conversion dependency is missing. Check the setup in the README.") from error
    if result.returncode:
        if "sign in to confirm" in result.stderr.casefold():
            raise ConversionError("YouTube requested sign-in from this network. Try again from your local connection.")
        if "this video is unavailable" in result.stderr.casefold():
            raise ConversionError("YouTube says this video is unavailable. Check that the link works without signing in.")
        print(result.stderr.strip()[-2400:], file=sys.stderr)
        raise ConversionError(message)


def download(video, target, folder):
    if not VIDEO_ID.fullmatch(video) or target not in FORMATS:
        raise ConversionError("Invalid video or format.")
    if find_spec("yt_dlp") is None or not all(shutil.which(name) for name in ("ffmpeg", "ffprobe", "node")):
        raise ConversionError("Install yt-dlp, FFmpeg, FFprobe, and Node.js using the README.")
    selector = "ba/b" if target == "mp3" else "bv[height<=1080]+ba/b[height<=1080]"
    run(
        [
            sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
            "--no-cache-dir", "--quiet", "--no-progress", "--no-warnings", "--socket-timeout", "15",
            "--retries", "2", "--fragment-retries", "2", "--no-overwrites",
            "--match-filters", "!is_live & duration > 0 & duration <= 1800",
            "--max-filesize", "150M", "--merge-output-format", "mkv",
            "--no-js-runtimes", "--js-runtimes", "node", "--format", selector, "-o", "source.%(ext)s",
            "--", f"https://www.youtube.com/watch?v={video}",
        ],
        cwd=folder, timeout=240,
        message="YouTube could not provide this video. Try another public video or update yt-dlp.",
    )
    candidates = [
        file for file in folder.glob("source.*")
        if re.fullmatch(r"source\.[a-z0-9]+", file.name) and file.suffix not in {".part", ".ytdl"}
    ]
    if len(candidates) != 1 or not candidates[0].stat().st_size:
        raise ConversionError("No media downloaded. Choose a finished video of 30 minutes or less.")
    return candidates[0]


def encode(source, target, folder):
    destination = folder / f"download.{target}"
    settings = {
        "mp3": ["-map", "0:a:0", "-c:a", "libmp3lame", "-q:a", "2"],
        "mp4": [
            "-map", "0:v:0", "-map", "0:a:0", "-c:v", "libx264",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p",
            "-preset", "veryfast", "-threads", "4", "-crf", "23", "-c:a", "aac",
            "-b:a", "160k", "-movflags", "+faststart",
        ],
    }
    run(
        [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-i", str(source), *settings[target], "-map_metadata", "-1",
            "-fs", str(MAX_OUTPUT + 1), str(destination),
        ],
        cwd=folder, timeout=300,
        message="The media could not be converted to this format.",
    )
    size = destination.stat().st_size if destination.is_file() else 0
    if not size or size > MAX_OUTPUT:
        raise ConversionError("The download exceeds the 150 MB limit. Try a shorter video.")
    return destination


def convert(video, target, folder):
    return encode(download(video, target, folder), target, folder)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def allowed_origin(self):
        origin = self.headers.get("Origin")
        return self.valid_host() and origin in {
            PAGES_ORIGIN, f"http://{self.headers.get('Host')}"
        }

    def do_OPTIONS(self):
        if self.path != "/api/convert" or not self.allowed_origin():
            self.problem(403, "Use the Cutwave site or the local app.")
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if self.headers.get("Access-Control-Request-Private-Network") == "true":
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def end_headers(self):
        if self.path == "/api/convert" and self.allowed_origin():
            self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
            self.send_header("Vary", "Origin")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        )
        super().end_headers()

    def valid_host(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def respond(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def problem(self, status, message):
        self.respond(status, json.dumps({"error": message}).encode(), "application/json")

    def do_GET(self):
        if not self.valid_host():
            self.problem(403, "Open the app on localhost.")
            return
        asset = ASSETS.get(self.path)
        if asset is None:
            self.problem(404, "Page not found.")
            return
        path, mime = asset
        self.respond(200, (PUBLIC / path).read_bytes(), mime)

    def do_POST(self):
        if not self.valid_host():
            self.problem(403, "Open the app on localhost.")
            return
        origin = self.headers.get("Origin")
        if origin and not self.allowed_origin():
            self.problem(403, "Submit the link from the app.")
            return
        if self.path != "/api/convert":
            self.problem(404, "Page not found.")
            return
        if self.headers.get_content_type() != "application/json":
            self.problem(415, "Send a JSON request.")
            return
        try:
            size = self.headers.get("Content-Length", "").strip()
            if not re.fullmatch(r"[0-9]{1,5}", size) or "Transfer-Encoding" in self.headers:
                raise ValueError("Invalid request length.")
            length = int(size)
            if not 0 < length <= 4096:
                raise ValueError("The request is empty or too large.")
            self.connection.settimeout(10)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Send a video link and format.")
            video = youtube_id(data.get("url"))
            target = data.get("format")
            if not isinstance(target, str) or target not in FORMATS:
                raise ValueError("Choose MP4 or MP3.")
        except (json.JSONDecodeError, UnicodeError, TimeoutError, RecursionError):
            self.problem(400, "The request could not be read.")
            return
        except ValueError as error:
            self.problem(400, str(error))
            return
        if not CONVERSION_SLOT.acquire(blocking=False):
            self.problem(429, "A conversion is already running. Try again when it finishes.")
            return
        try:
            with TemporaryDirectory(prefix="cutwave-") as temp:
                try:
                    output = convert(video, target, Path(temp))
                except ConversionError as error:
                    self.problem(422, str(error))
                    return
                except OSError as error:
                    print(error, file=sys.stderr)
                    self.problem(500, "The app could not prepare the download.")
                    return
                with output.open("rb") as file:
                    self.send_response(200)
                    self.send_header("Content-Type", FORMATS[target])
                    self.send_header("Content-Disposition", f'attachment; filename="youtube-{video}.{target}"')
                    self.send_header("Content-Length", str(output.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(file, self.wfile, 64 * 1024)
        except (ConnectionError, TimeoutError):
            pass
        finally:
            CONVERSION_SLOT.release()


def main():
    parser = argparse.ArgumentParser(description="Run the YouTube Media Converter locally.")
    parser.add_argument("--port", type=int, default=8723)
    parser.add_argument("--open", action="store_true", help="Open the local page in your browser.")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"YouTube Media Converter is ready at http://127.0.0.1:{server.server_port}", flush=True)
        if args.open:
            webbrowser.open(f"http://127.0.0.1:{server.server_port}/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
