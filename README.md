# Cutwave

[Open Cutwave on GitHub Pages](https://wyu6609.github.io/youtube-converter-web/)

Paste a single YouTube video or Short, then choose MP4 for video with sound or MP3 for audio. Use only media you own or have permission to download.

## Web service

GitHub Pages hosts the interface. On submission, the site opens a provider in a separate tab using a canonical watch link. The page strips playlists, timestamps and sharing codes. The provider receives your IP address and video ID and may ask you to confirm the download.

- MP4 opens the public Cobalt web interface at [cobalt.wbreiler.com](https://cobalt.wbreiler.com/), using its [link prefill](https://github.com/zImPatrick/cobalt/blob/main/web/README.md#link-prefill). Choose Auto and H.264 for MP4 if needed. The provider can remember previous settings.
- MP3 opens [Samplecut](https://samplecut.app/). Select the full track and MP3 in its editor.

These independent sites handle their own availability, format support, limits and privacy. The Pages app cannot see the outcome in another tab. If a download is blocked or the exact format matters, use the local app.

## Local app

The local app uses yt-dlp, Node.js, FFmpeg and FFprobe. It serves the same interface on the loopback address and returns files directly, without the web providers. One job runs at a time. The limits are 30 minutes and 150 MB per output. Video is encoded to MP4 with H.264 and AAC, up to 1080p. Audio is encoded to MP3. The app uses a temporary directory and removes it when the request finishes.

### Windows

Install Python 3.11 or newer with the Python launcher. [Download and extract the ZIP](https://github.com/wyu6609/youtube-converter-web/archive/refs/heads/main.zip), then double-click **Start Windows.cmd**. First launch downloads the dependencies into a virtual environment. Use the tab it opens and leave the terminal open while converting.

### macOS and Linux

From the extracted project directory with Python 3.11 or newer installed, run the following commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python run_local.py
```

### Manual setup

With Node.js 22+, FFmpeg and FFprobe already installed, install `yt-dlp[default]` in a Python 3.11+ virtual environment and run `python server.py --open`. The server binds only to [127.0.0.1 on port 8723](http://127.0.0.1:8723/). Stop it with Ctrl+C. To update yt-dlp, run `python -m pip install -U "yt-dlp[default]"` in the activated environment.

The Pages option **This computer** can call the running local app if your browser permits local network access. The allowed web origin is `https://wyu6609.github.io`, which is shared by projects hosted under this account. Use the loopback page directly if the browser blocks the connection. Only run the server while in use. Some public videos and networks require YouTube sign-in. Live, private or restricted videos can fail.

## Checks

```sh
node --test tests/links.test.js
python -m unittest discover -s tests -v
```

The codec test requires FFmpeg and FFprobe on PATH. To check direct browser downloads with a generated clip, install Google Chrome and Playwright for Node, then run `python -m tests.browser_local`. This substitutes the video source only, preserving the real transcoding, transfer, browser save and codec checks. The optional live test requires a permitted YouTube link in `CUTWAVE_SMOKE_URL`. The default tests use generated media and do not submit videos to external providers.

For a live check, run the **Check Cutwave** workflow manually or include `[live]` in the commit message. This checks the provider home pages and separately asks the local converter to fetch the ten-second youtube-dl test video. It removes the resulting files. Hosted runners can encounter a YouTube sign-in requirement even when local downloads work.
