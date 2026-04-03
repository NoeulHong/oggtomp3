import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QPushButton,
    QComboBox, QDialogButtonBox, QHBoxLayout,
    QVBoxLayout, QFileDialog, QMessageBox, QLabel,
)
from PyQt6.QtCore import Qt


SAMPLE_RATES = [8000, 16000, 22050, 44100, 48000]
BITRATES = ["64k", "128k", "192k", "256k", "320k"]


class SettingsDialog(QDialog):
    def __init__(self, parent, input_paths: list, target_ext: str):
        super().__init__(parent)
        self.input_paths = input_paths
        self.target_ext = target_ext  # "mp3", "ogg", or "mixed"
        self.setWindowTitle("변환 설정")
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self):
        is_single = len(self.input_paths) == 1
        default_dir = str(Path(self.input_paths[0]).parent)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(10)

        # 출력 파일명 (단일 파일일 때만)
        self.name_edit = None
        if is_single:
            stem = Path(self.input_paths[0]).stem
            ext = self.target_ext if self.target_ext != "mixed" else (
                "mp3" if Path(self.input_paths[0]).suffix.lower() == ".ogg" else "ogg"
            )
            default_name = f"{stem}.{ext}"
            self.name_edit = QLineEdit(default_name)
            form.addRow("출력 파일명:", self.name_edit)
        else:
            note = QLabel("원본 파일명을 유지하며 확장자만 변경됩니다.")
            note.setStyleSheet("color: #666; font-size: 12px;")
            form.addRow("파일명:", note)

        # 저장 경로
        path_layout = QHBoxLayout()
        self.path_edit = QLineEdit(default_dir)
        browse_btn = QPushButton("폴더 선택")
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._browse_folder)
        path_layout.addWidget(self.path_edit)
        path_layout.addWidget(browse_btn)
        form.addRow("저장 경로:", path_layout)

        # 샘플레이트
        self.sr_combo = QComboBox()
        for sr in SAMPLE_RATES:
            self.sr_combo.addItem(f"{sr:,} Hz", sr)
        self.sr_combo.setCurrentIndex(SAMPLE_RATES.index(44100))
        form.addRow("샘플레이트:", self.sr_combo)

        # 채널
        self.ch_combo = QComboBox()
        self.ch_combo.addItem("Stereo (2채널)", 2)
        self.ch_combo.addItem("Mono (1채널)", 1)
        form.addRow("채널:", self.ch_combo)

        # 비트레이트
        self.br_combo = QComboBox()
        for br in BITRATES:
            self.br_combo.addItem(br, br)
        self.br_combo.setCurrentIndex(BITRATES.index("128k"))
        form.addRow("비트레이트:", self.br_combo)

        # 버튼
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("확인")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("취소")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.setSpacing(16)
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "저장 폴더 선택", self.path_edit.text()
        )
        if folder:
            self.path_edit.setText(folder)

    def _validate_and_accept(self):
        directory = self.path_edit.text().strip()
        if not directory or not os.path.isdir(directory):
            QMessageBox.warning(self, "오류", "유효한 저장 경로를 선택하세요.")
            return

        if self.name_edit is not None:
            name = self.name_edit.text().strip()
            if not name:
                QMessageBox.warning(self, "오류", "출력 파일명을 입력하세요.")
                return
            ext = self.target_ext if self.target_ext != "mixed" else (
                "mp3" if Path(self.input_paths[0]).suffix.lower() == ".ogg" else "ogg"
            )
            if not name.lower().endswith(f".{ext}"):
                name = f"{name}.{ext}"
                self.name_edit.setText(name)
            output_path = os.path.join(directory, name)
            if os.path.exists(output_path):
                reply = QMessageBox.question(
                    self, "파일 덮어쓰기",
                    f"'{name}' 파일이 이미 존재합니다.\n덮어쓰시겠습니까?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

        self.accept()

    def get_settings(self) -> dict:
        directory = self.path_edit.text().strip()
        result = {
            "directory": directory,
            "sample_rate": self.sr_combo.currentData(),
            "channels": self.ch_combo.currentData(),
            "bitrate": self.br_combo.currentData(),
        }
        if self.name_edit is not None:
            name = self.name_edit.text().strip()
            ext = self.target_ext if self.target_ext != "mixed" else (
                "mp3" if Path(self.input_paths[0]).suffix.lower() == ".ogg" else "ogg"
            )
            if not name.lower().endswith(f".{ext}"):
                name = f"{name}.{ext}"
            result["output_path"] = os.path.join(directory, name)
        return result
