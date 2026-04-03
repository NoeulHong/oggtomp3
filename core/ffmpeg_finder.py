import shutil
import os
import sys


class FFmpegNotFoundError(Exception):
    pass


def _bundle_dir() -> str:
    """PyInstaller 번들 내부 경로 (없으면 소스 루트)."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def find_ffmpeg() -> str:
    candidates = [
        os.path.join(_bundle_dir(), "ffmpeg"),   # 번들 내장
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg",
    ]

    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path

    found = shutil.which("ffmpeg")
    if found:
        return found

    raise FFmpegNotFoundError(
        "ffmpeg를 찾을 수 없습니다.\n"
        "Homebrew로 설치하세요: brew install ffmpeg"
    )


def find_ffprobe():
    candidates = [
        os.path.join(_bundle_dir(), "ffprobe"),  # 번들 내장
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "/usr/bin/ffprobe",
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return shutil.which("ffprobe")
