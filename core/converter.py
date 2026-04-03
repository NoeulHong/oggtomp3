import subprocess
from dataclasses import dataclass
from PyQt6.QtCore import QThread, pyqtSignal


@dataclass
class ConversionJob:
    input_path: str
    output_path: str
    sample_rate: int
    channels: int
    bitrate: str


class ConversionThread(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, job: ConversionJob, ffmpeg_path: str):
        super().__init__()
        self.job = job
        self.ffmpeg_path = ffmpeg_path

    def run(self):
        try:
            cmd = self._build_command()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if result.returncode == 0:
                self.finished.emit(True, "")
            else:
                self.finished.emit(False, result.stderr)
        except subprocess.TimeoutExpired:
            self.finished.emit(False, "변환 시간 초과 (5분)")
        except Exception as e:
            self.finished.emit(False, str(e))

    def _build_command(self) -> list[str]:
        job = self.job
        ext = job.output_path.rsplit(".", 1)[-1].lower()

        cmd = [
            self.ffmpeg_path,
            "-y",
            "-i", job.input_path,
            "-ar", str(job.sample_rate),
            "-ac", str(job.channels),
        ]

        if ext == "mp3":
            cmd += ["-b:a", job.bitrate]
        else:
            cmd += ["-c:a", "libvorbis", "-b:a", job.bitrate]

        cmd.append(job.output_path)
        return cmd
