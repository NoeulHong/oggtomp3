import os
import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QListWidgetItem,
    QProgressDialog, QMessageBox, QLabel, QGroupBox, QFormLayout,
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal

from ui.drop_zone import DropZone
from ui.settings_dialog import SettingsDialog
from core.converter import ConversionJob, ConversionThread
from core.file_info import get_audio_info


class InfoWorker(QThread):
    """ffprobe를 백그라운드에서 실행해 파일 정보를 가져온다."""
    result = pyqtSignal(str, dict)  # (path, info)

    def __init__(self, path: str, ffprobe_path: str):
        super().__init__()
        self.path = path
        self.ffprobe_path = ffprobe_path

    def run(self):
        info = get_audio_info(self.path, self.ffprobe_path)
        self.result.emit(self.path, info)


class MainWindow(QMainWindow):
    def __init__(self, ffmpeg_path: str, ffprobe_path: str):
        super().__init__()
        self.ffmpeg_path = ffmpeg_path
        self.ffprobe_path = ffprobe_path
        self._files = []
        self._info_cache = {}     # path -> info dict
        self._queue = []
        self._thread = None
        self._info_worker = None
        self._progress = None
        self._done_count = 0
        self._fail_count = 0
        self._output_dir = None
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)

        # 드롭존
        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self._on_files_dropped)
        layout.addWidget(self.drop_zone)

        # 파일 목록
        self.file_list = QListWidget()
        self.file_list.setAlternatingRowColors(True)
        self.file_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #ddd;
                border-radius: 6px;
                font-size: 13px;
            }
            QListWidget::item { padding: 5px 8px; }
            QListWidget::item:alternate { background-color: #f9f9f9; }
        """)
        self.file_list.currentRowChanged.connect(self._on_selection_changed)
        layout.addWidget(self.file_list)

        # 파일 수 표시
        self.count_label = QLabel("파일 없음")
        self.count_label.setStyleSheet("color: #888; font-size: 12px;")
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.count_label)

        # 파일 정보 패널
        self.info_box = QGroupBox("파일 정보")
        info_form = QFormLayout(self.info_box)
        info_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        info_form.setSpacing(5)

        def _lbl():
            l = QLabel("—")
            l.setStyleSheet("font-size: 13px;")
            return l

        self.lbl_name     = _lbl()
        self.lbl_format   = _lbl()
        self.lbl_size     = _lbl()
        self.lbl_duration = _lbl()
        self.lbl_sr       = _lbl()
        self.lbl_ch       = _lbl()
        self.lbl_br       = _lbl()
        self.lbl_dir      = _lbl()

        info_form.addRow("파일명:", self.lbl_name)
        info_form.addRow("형식:", self.lbl_format)
        info_form.addRow("크기:", self.lbl_size)
        info_form.addRow("길이:", self.lbl_duration)
        info_form.addRow("샘플레이트:", self.lbl_sr)
        info_form.addRow("채널:", self.lbl_ch)
        info_form.addRow("비트레이트:", self.lbl_br)
        info_form.addRow("변환 방향:", self.lbl_dir)

        self.info_box.setVisible(False)
        layout.addWidget(self.info_box)

        # 버튼 행
        btn_layout = QHBoxLayout()

        self.clear_btn = QPushButton("목록 지우기")
        self.clear_btn.setEnabled(False)
        self.clear_btn.setFixedHeight(34)
        self.clear_btn.setStyleSheet("""
            QPushButton { border: 1px solid #ccc; border-radius: 6px; font-size: 13px; }
            QPushButton:hover { background-color: #f0f0f0; }
            QPushButton:disabled { color: #bbb; }
        """)
        self.clear_btn.clicked.connect(self._clear_list)
        btn_layout.addWidget(self.clear_btn)

        btn_layout.addStretch()

        self.convert_btn = QPushButton("변환")
        self.convert_btn.setEnabled(False)
        self.convert_btn.setFixedWidth(120)
        self.convert_btn.setFixedHeight(34)
        self.convert_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a90d9;
                color: white;
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #3a7bc8; }
            QPushButton:disabled { background-color: #c0c0c0; }
        """)
        self.convert_btn.clicked.connect(self._on_convert_clicked)
        btn_layout.addWidget(self.convert_btn)

        layout.addLayout(btn_layout)

    # ── 파일 드롭 ──────────────────────────────────────────────
    def _on_files_dropped(self, paths: list):
        existing = set(self._files)
        for path in paths:
            if path not in existing:
                self._files.append(path)
                existing.add(path)
                self._add_list_item(path)
        self._refresh_ui()

    def _add_list_item(self, path: str):
        ext = Path(path).suffix.lower()
        target = "MP3" if ext == ".ogg" else "OGG"
        size = self._format_size(os.path.getsize(path))
        label = f"{Path(path).name}   [{ext.lstrip('.').upper()} → {target}]   {size}"
        item = QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole, path)
        self.file_list.addItem(item)

    def _clear_list(self):
        self._files.clear()
        self._info_cache.clear()
        self.file_list.clear()
        self.info_box.setVisible(False)
        self._refresh_ui()

    def _refresh_ui(self):
        count = len(self._files)
        has = count > 0
        self.convert_btn.setEnabled(has)
        self.clear_btn.setEnabled(has)
        self.count_label.setText(f"{count}개 파일" if has else "파일 없음")

    # ── 파일 정보 패널 ──────────────────────────────────────────
    def _on_selection_changed(self, row: int):
        if row < 0 or row >= len(self._files):
            self.info_box.setVisible(False)
            return

        path = self._files[row]
        ext = Path(path).suffix.lower()
        target = "MP3" if ext == ".ogg" else "OGG"

        self.lbl_name.setText(Path(path).name)
        self.lbl_format.setText(ext.lstrip(".").upper())
        self.lbl_size.setText(self._format_size(os.path.getsize(path)))
        self.lbl_dir.setText(f"{ext.lstrip('.').upper()} → {target}")
        self.lbl_duration.setText("읽는 중...")
        self.lbl_sr.setText("읽는 중...")
        self.lbl_ch.setText("읽는 중...")
        self.lbl_br.setText("읽는 중...")
        self.info_box.setVisible(True)

        if path in self._info_cache:
            self._apply_info(self._info_cache[path])
        else:
            self._info_worker = InfoWorker(path, self.ffprobe_path)
            self._info_worker.result.connect(self._on_info_ready)
            self._info_worker.start()

    def _on_info_ready(self, path: str, info: dict):
        self._info_cache[path] = info
        # 현재 선택된 파일과 같을 때만 표시
        row = self.file_list.currentRow()
        if 0 <= row < len(self._files) and self._files[row] == path:
            self._apply_info(info)

    def _apply_info(self, info: dict):
        self.lbl_duration.setText(info.get("duration", "—"))
        self.lbl_sr.setText(info.get("sample_rate", "—"))
        self.lbl_ch.setText(info.get("channels", "—"))
        self.lbl_br.setText(info.get("bitrate", "—"))

    # ── 변환 ───────────────────────────────────────────────────
    def _on_convert_clicked(self):
        if not self._files:
            return

        exts = {Path(p).suffix.lower() for p in self._files}
        if exts == {".ogg"}:
            target_ext = "mp3"
        elif exts == {".mp3"}:
            target_ext = "ogg"
        else:
            target_ext = "mixed"

        dialog = SettingsDialog(self, self._files, target_ext)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        settings = dialog.get_settings()
        directory = settings["directory"]
        self._output_dir = directory

        self._queue = []
        for path in self._files:
            ext = Path(path).suffix.lower()
            out_ext = "mp3" if ext == ".ogg" else "ogg"
            if "output_path" in settings:
                out_path = settings["output_path"]
            else:
                out_path = os.path.join(directory, f"{Path(path).stem}.{out_ext}")
            self._queue.append(ConversionJob(
                input_path=path,
                output_path=out_path,
                sample_rate=settings["sample_rate"],
                channels=settings["channels"],
                bitrate=settings["bitrate"],
            ))

        self._done_count = 0
        self._fail_count = 0
        total = len(self._queue)

        self._progress = QProgressDialog("준비 중...", None, 0, total, self)
        self._progress.setWindowTitle("변환 중")
        self._progress.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress.setCancelButton(None)
        self._progress.setMinimumDuration(0)
        self._progress.setValue(0)
        self._progress.show()

        self._run_next()

    def _run_next(self):
        if not self._queue:
            self._on_all_done()
            return

        job = self._queue.pop(0)
        total = self._done_count + self._fail_count + len(self._queue) + 1
        current = self._done_count + self._fail_count + 1
        self._progress.setLabelText(
            f"변환 중... ({current} / {total})\n{Path(job.input_path).name}"
        )
        self._progress.setValue(current - 1)

        self._thread = ConversionThread(job, self.ffmpeg_path)
        self._thread.finished.connect(self._on_one_done)
        self._thread.start()

    def _on_one_done(self, success: bool, message: str):
        if success:
            self._done_count += 1
        else:
            self._fail_count += 1
        QTimer.singleShot(0, self._run_next)

    def _on_all_done(self):
        total = self._done_count + self._fail_count
        self._progress.setValue(total)
        self._progress.close()
        self._progress = None

        if self._fail_count == 0:
            msg = QMessageBox(self)
            msg.setWindowTitle("변환 완료")
            msg.setText(f"{self._done_count}개 파일이 모두 변환되었습니다.")
            msg.setIcon(QMessageBox.Icon.Information)
            finder_btn = msg.addButton("Finder에서 열기", QMessageBox.ButtonRole.ActionRole)
            msg.addButton(QMessageBox.StandardButton.Ok)
            msg.exec()
            if msg.clickedButton() == finder_btn:
                subprocess.run(["open", self._output_dir])
        else:
            QMessageBox.warning(
                self, "변환 완료",
                f"완료: {self._done_count}개 성공 / {self._fail_count}개 실패"
            )

    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
