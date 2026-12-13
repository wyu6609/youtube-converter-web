"""Launch the app with the FFmpeg binaries from the virtual environment."""
import sys
import static_ffmpeg
import server

if __name__ == "__main__":
    static_ffmpeg.add_paths()
    sys.argv.append("--open")
    server.main()
