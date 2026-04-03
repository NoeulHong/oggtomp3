import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from core.ffmpeg_finder import find_ffmpeg, find_ffprobe, FFmpegNotFoundError
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("OGG ↔ MP3 변환기")

    try:
        ffmpeg_path = find_ffmpeg()
    except FFmpegNotFoundError as e:
        QMessageBox.critical(
            None, "ffmpeg 없음",
            str(e),
        )
        sys.exit(1)

    ffprobe_path = find_ffprobe() or ffmpeg_path.replace("ffmpeg", "ffprobe")

    window = MainWindow(ffmpeg_path=ffmpeg_path, ffprobe_path=ffprobe_path)
    window.setWindowTitle("OGG ↔ MP3 변환기")
    window.resize(480, 540)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
