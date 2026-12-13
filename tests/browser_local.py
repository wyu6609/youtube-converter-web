"""Exercise the UI, loopback server, FFmpeg, and download save with a generated clip."""
import subprocess
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

import server


def check_local():
    with TemporaryDirectory() as work, ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
        clip = Path(work) / "input.mkv"
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi",
            "-i", "testsrc2=size=160x90:rate=24", "-f", "lavfi", "-i", "sine=frequency=440",
            "-t", "1", "-c:v", "ffv1", "-c:a", "pcm_s16le", str(clip)
        ], check=True, timeout=15)
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            with patch("server.download", return_value=clip) as source:
                subprocess.run(["node", "tests/direct.cjs", f"http://127.0.0.1:{http.server_port}/", work],
                               check=True, timeout=90)
                assert [call.args[:2] for call in source.call_args_list] == [
                    ("BaW_jenozKc", "mp4"), ("BaW_jenozKc", "mp3")
                ]
        finally:
            http.shutdown()
            thread.join()


if __name__ == "__main__":
    check_local()
