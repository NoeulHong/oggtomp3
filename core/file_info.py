import json
import os
import subprocess


def get_audio_info(path: str, ffprobe_path: str) -> dict:
    """ffprobe로 오디오 파일 메타데이터를 반환한다."""
    try:
        result = subprocess.run(
            [
                ffprobe_path,
                "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                "-show_format",
                path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        data = json.loads(result.stdout)
    except Exception:
        return {}

    audio = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "audio"),
        {},
    )
    fmt = data.get("format", {})

    duration_sec = float(fmt.get("duration") or audio.get("duration") or 0)
    minutes = int(duration_sec // 60)
    seconds = int(duration_sec % 60)

    sample_rate = int(audio.get("sample_rate") or 0)
    channels = int(audio.get("channels") or 0)
    ch_label = {1: "Mono (1채널)", 2: "Stereo (2채널)"}.get(channels, f"{channels}채널")

    bit_rate = int(
        audio.get("bit_rate")
        or fmt.get("bit_rate")
        or 0
    )
    bit_rate_kbps = f"{bit_rate // 1000} kbps" if bit_rate else "—"

    codec = audio.get("codec_name", "").upper()
    size = os.path.getsize(path)

    return {
        "codec": codec,
        "duration": f"{minutes}:{seconds:02d}" if duration_sec else "—",
        "sample_rate": f"{sample_rate:,} Hz" if sample_rate else "—",
        "channels": ch_label if channels else "—",
        "bitrate": bit_rate_kbps,
        "size": size,
    }
