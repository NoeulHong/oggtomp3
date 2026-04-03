import os
from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent

ACCEPTED_EXTS = {".ogg", ".mp3"}

STYLE_NORMAL = """
    QLabel {
        border: 2px dashed #aaaaaa;
        border-radius: 12px;
        background-color: #f5f5f5;
        color: #888888;
        font-size: 14px;
    }
"""

STYLE_HOVER = """
    QLabel {
        border: 2px dashed #4a90d9;
        border-radius: 12px;
        background-color: #e8f0fb;
        color: #4a90d9;
        font-size: 14px;
    }
"""


class DropZone(QLabel):
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setText("OGG 또는 MP3 파일을 여기에 드래그 앤 드롭하세요\n(여러 파일 동시 가능)")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAcceptDrops(True)
        self.setMinimumSize(380, 100)
        self.setMaximumHeight(120)
        self.setStyleSheet(STYLE_NORMAL)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            paths = [url.toLocalFile() for url in event.mimeData().urls()]
            if any(self._is_valid(p) for p in paths):
                event.acceptProposedAction()
                self.setStyleSheet(STYLE_HOVER)
                return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.setStyleSheet(STYLE_NORMAL)

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet(STYLE_NORMAL)
        valid = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if self._is_valid(url.toLocalFile())
        ]
        if valid:
            self.files_dropped.emit(valid)
        else:
            event.ignore()

    def _is_valid(self, path: str) -> bool:
        ext = os.path.splitext(path)[1].lower()
        return ext in ACCEPTED_EXTS
