# OGG ↔ MP3 변환기 개발 로그

---

## 2026-04-02

### v1.0 — 초기 구현

**목표**
OGG ↔ MP3 양방향 변환 데스크탑 앱 신규 개발.
드래그 앤 드롭으로 파일을 입력받고, 변환 전 샘플레이트·채널·비트레이트를 설정할 수 있는 다이얼로그를 제공한다.

**기술 스택 선정**
- tkinterdnd2 검토 → macOS arm64에서 불안정한 것으로 확인, 제외
- Electron 검토 → 설정 복잡, 번들 크기 과대, 제외
- **Python + PyQt6 + ffmpeg(subprocess)** 채택
  - Qt 네이티브 드래그 앤 드롭이 macOS에서 안정적
  - ffmpeg은 이미 Homebrew로 설치되어 있어 별도 설치 불필요

**환경**
- macOS arm64 (Apple Silicon)
- Python 3.9 x86_64 (`/usr/local/bin/python3.9`, Rosetta 2로 실행)
- ffmpeg 4.4.1 x86_64 (`/usr/local/bin/ffmpeg`)
- PyQt6 6.10.2

**venv 생성 중 발생한 문제**
- `/usr/local/bin/python3.9 -m venv .venv` 로 생성했으나 `.venv/bin/python`이 시스템 Python 3.8.2로 심볼릭 링크되는 문제 발생
- `.venv/bin/python3.9`를 명시적으로 사용하도록 `run.sh` 작성

**생성 파일**
```
main.py
requirements.txt
core/ffmpeg_finder.py   — ffmpeg/ffprobe 바이너리 경로 탐색
core/converter.py       — ConversionJob dataclass + QThread 변환 실행
ui/drop_zone.py         — QLabel 기반 드래그 앤 드롭 위젯
ui/settings_dialog.py   — 변환 설정 QDialog (파일명, 저장 경로, 샘플레이트, 채널, 비트레이트)
ui/main_window.py       — 메인 창
run.sh                  — 직접 실행용 쉘 스크립트
```

**변환 명령어**
- OGG → MP3: `ffmpeg -y -i input.ogg -ar {sr} -ac {ch} -b:a {br} output.mp3`
- MP3 → OGG: `ffmpeg -y -i input.mp3 -ar {sr} -ac {ch} -c:a libvorbis -b:a {br} output.ogg`

---

### v1.1 — 더블클릭 실행 앱 (.app) 추가

**배경**
터미널 없이 실행할 수 있는 방법 요청.

**구현**
1. `run.sh` 작성 — `$DIR/.venv/bin/python3.9 $DIR/main.py` 실행
2. `osacompile`로 AppleScript `.app` 생성
   ```
   do shell script "/bin/bash /path/to/run.sh > /tmp/ogg-mp3.log 2>&1 &"
   ```

**발생한 문제**
- 1차: AppleScript에서 경로 내 한글·공백 이스케이프 실패 → `run.sh` 중간 래퍼를 두어 해결
- 2차: `.venv/bin/python`이 PyQt6 없는 Python 3.8로 연결 → `python3.9` 명시 사용

**생성 파일**
```
OGG-MP3 변환기.app   — Finder 더블클릭 실행용
```

---

### v1.2 — 다중 파일 일괄 변환

**배경**
여러 파일을 한 번에 변환하는 기능 요청.

**변경 사항**

| 파일 | 변경 내용 |
|---|---|
| `ui/drop_zone.py` | `file_dropped(str)` → `files_dropped(list)` 시그널로 변경. 드롭 시 유효한 파일 전체를 한 번에 emit |
| `ui/settings_dialog.py` | 단일/다중 모드 분기. 다중 파일 시 파일명 필드 숨기고 안내 문구 표시. OGG+MP3 혼합 드롭(`mixed`) 처리 추가 |
| `ui/main_window.py` | 단일 파일 정보 패널 → `QListWidget` 목록으로 교체. 중복 파일 제외 로직 추가. 순차 변환 큐(`_queue`) 구현. `(1 / N)` 형식 진행 표시. 완료 시 성공/실패 개수 요약 알림 |

**변환 흐름**
1. 파일 목록에서 ConversionJob 리스트 생성
2. `_run_next()`가 큐에서 하나씩 꺼내 `ConversionThread` 실행
3. `finished` 시그널 수신 → `QTimer.singleShot(0, _run_next)`로 다음 파일 처리
4. 큐 소진 시 `_on_all_done()` 호출

---

### v1.3 — 파일 정보 패널 추가

**배경**
목록에서 파일 선택 시 오디오 메타데이터를 표시하는 기능 요청.

**변경 사항**

| 파일 | 변경 내용 |
|---|---|
| `core/file_info.py` | 신규. `ffprobe -print_format json -show_streams -show_format`으로 메타데이터 파싱. duration, sample_rate, channels, bitrate, codec 반환 |
| `ui/main_window.py` | `InfoWorker(QThread)` 추가 — ffprobe를 백그라운드에서 실행해 UI 블로킹 방지. `_info_cache` dict로 결과 캐싱. 목록 선택 시 정보 패널(`QGroupBox`) 표시 |
| `main.py` | `find_ffprobe()` 호출 추가. `ffprobe_path`를 `MainWindow`에 전달 |
| `main.py` | 기본 윈도우 크기 `480×420` → `480×540` 조정 |

**표시 항목**
파일명 / 형식 / 크기 / 길이 / 샘플레이트 / 채널 / 비트레이트 / 변환 방향

---

### v1.4 — PyInstaller 배포 빌드

**배경**
다른 사용자에게 배포 가능한 독립 실행 앱 요청.

**구현**
- `pyinstaller` 6.19.0 설치
- `build.spec` 작성 — ffmpeg, ffprobe 바이너리를 번들에 포함
- `core/ffmpeg_finder.py` 수정 — `sys._MEIPASS`(PyInstaller 번들 경로) 우선 탐색
- `codesign --sign -` 으로 임시 서명

**빌드 결과**
```
dist/OGG-MP3 변환기.app   153MB
dist/OGG-MP3-변환기.zip   209MB   ← 배포용
```

**수령자 실행 방법**
zip 압축 해제 → 앱 우클릭 → 열기 (최초 1회) → 이후 더블클릭

**제약**
- Apple 개발자 계정 없이 임시 서명(`-`)만 적용 → Gatekeeper 경고 발생
- 공식 배포 시 Apple Developer Program 등록 및 notarize 필요
- 현재 빌드는 x86_64 (Rosetta 2) — Intel Mac과 Apple Silicon Mac 모두 실행 가능

---

## 최종 파일 구조

```
변환 툴/
├── main.py
├── requirements.txt
├── build.spec
├── run.sh
├── log.md
├── OGG-MP3 변환기.app      ← 로컬 실행용 (더블클릭)
├── .venv/                  ← Python 3.9 가상환경
├── core/
│   ├── __init__.py
│   ├── ffmpeg_finder.py
│   ├── converter.py
│   └── file_info.py
├── ui/
│   ├── __init__.py
│   ├── drop_zone.py
│   ├── settings_dialog.py
│   └── main_window.py
└── dist/
    ├── OGG-MP3 변환기.app   ← 배포용 독립 앱
    └── OGG-MP3-변환기.zip   ← 배포용 압축 파일
```
