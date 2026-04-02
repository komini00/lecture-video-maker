"""온라인 강의 영상 자동화 파이프라인 설정"""
import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv()

# ── 경로 ──
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
TEMPLATE_DIR = BASE_DIR / "templates"

# ── ffmpeg (자동 탐색) ──
def _find_ffmpeg():
    # 1) 환경변수
    env_path = os.getenv("FFMPEG_PATH")
    if env_path and Path(env_path).exists():
        return env_path
    # 2) PATH에서 찾기
    found = shutil.which("ffmpeg")
    if found:
        return found
    # 3) imageio_ffmpeg 패키지
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        pass
    return "ffmpeg"

FFMPEG_PATH = _find_ffmpeg()

# ── OpenAI TTS 설정 ──
TTS_MODEL = "tts-1-hd"        # tts-1 (빠름) / tts-1-hd (고품질)
TTS_VOICE = "nova"             # alloy, echo, fable, onyx, nova, shimmer
TTS_SPEED = 1.0                # 0.25 ~ 4.0

# ── 슬라이드 설정 ──
SLIDE_WIDTH_PX = 1920
SLIDE_HEIGHT_PX = 1080
SLIDE_BG_COLOR = "1a1a2e"      # 다크 네이비
ACCENT_COLOR = "e94560"         # 포인트 레드
TEXT_COLOR = "ffffff"           # 본문 흰색
SUB_TEXT_COLOR = "b0b0b0"      # 보조 텍스트

# ── 영상 설정 ──
VIDEO_FPS = 30
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"
FADE_DURATION = 0.5            # 슬라이드 전환 페이드 (초)

# ── 자막 ──
SUBTITLE_FONT_SIZE = 24
