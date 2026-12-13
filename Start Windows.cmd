@echo off
setlocal
cd /d "%~dp0"
if not exist "server.py" goto missing
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || goto failed
)
call ".venv\Scripts\activate.bat" || goto failed
python -c "import sys; assert sys.version_info >= (3,11)" || goto failed
if not exist ".venv\cutwave-ready" (
  echo Installing the converter in .venv for this folder...
  python -m pip install -r requirements.txt || goto failed
  python -c "import static_ffmpeg; static_ffmpeg.add_paths(); import shutil; assert shutil.which('ffmpeg') and shutil.which('ffprobe') and shutil.which('node')" || goto failed
  echo ready>.venv\cutwave-ready
)
echo Keep this window open during downloads. Press Ctrl+C to stop.
python run_local.py || goto failed
exit /b 0
:missing
echo Extract the full ZIP before launching.
pause
exit /b 1
:failed
echo Check Python 3.11 or later, your connection and the setup steps in README.md.
pause
exit /b 1
