"""
온라인 강의 영상 자동화 파이프라인 — 메인 오케스트레이터

사용법:
    python run.py input/강의원고.json
    python run.py input/강의원고.json --skip-tts   # TTS 스킵 (이미 생성된 음성 사용)
    python run.py input/강의원고.json --skip-ppt    # PPT 스킵 (이미 생성된 PPT 사용)

입력 JSON 형식:
{
    "title": "강의 제목",
    "subtitle": "부제목 (선택)",
    "slides": [
        {
            "title": "슬라이드 제목",
            "bullets": ["항목1", "항목2"],
            "script": "이 슬라이드에서 설명할 대본 내용..."
        },
        ...
    ]
}
"""
import sys
import json
import argparse
import time
from pathlib import Path

# 프로젝트 경로 설정
sys.path.insert(0, str(Path(__file__).parent))

from config import OUTPUT_DIR
from slide_maker import create_presentation
from tts_maker import generate_all_speeches
from slide_to_image import pptx_to_images_playwright
from video_composer import compose_video
from subtitle_maker import generate_srt
from bg_generator import generate_all_backgrounds


def sanitize_filename(name: str) -> str:
    """파일명에 사용할 수 없는 문자 제거"""
    for ch in r'\/:*?"<>|':
        name = name.replace(ch, "")
    return name.strip()[:50]


def run_pipeline(input_json: Path, skip_tts=False, skip_ppt=False):
    """전체 파이프라인 실행"""
    start_time = time.time()

    # ── 입력 로드 ──
    with open(input_json, "r", encoding="utf-8") as f:
        lecture = json.load(f)

    title = lecture["title"]
    safe_title = sanitize_filename(title)
    work_dir = OUTPUT_DIR / safe_title
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  강의 영상 자동화 파이프라인")
    print(f"  제목: {title}")
    print(f"  슬라이드: {len(lecture['slides'])}장")
    print(f"  출력: {work_dir}")
    print(f"{'='*60}\n")

    # ── STEP 0: 배경 일러스트 생성 ──
    bg_dir = work_dir / "backgrounds"
    bg_images = None
    if bg_dir.exists() and list(bg_dir.glob("*.png")):
        print(f"[STEP 0] 배경 이미지 재사용: {bg_dir}")
        bg_images = sorted(bg_dir.glob("*.png"))
    else:
        print("[STEP 0] DALL-E 배경 일러스트 생성...")
        bg_images = generate_all_backgrounds(lecture, bg_dir)

    # ── STEP 1: PPT 생성 ──
    pptx_path = work_dir / f"{safe_title}.pptx"
    if skip_ppt and pptx_path.exists():
        print(f"[STEP 1] PPT 스킵 (기존 파일 사용): {pptx_path}")
    else:
        print("[STEP 1] PPT 슬라이드 생성 (배경 + 하이라이트 + 불렛순차)...")
        pptx_path = create_presentation(lecture, pptx_path, bg_images=bg_images)

    # ── STEP 2: TTS 음성 생성 ──
    audio_dir = work_dir / "audio"
    scripts = [s["script"] for s in lecture["slides"] if s.get("script")]

    if skip_tts and audio_dir.exists() and list(audio_dir.glob("*.mp3")):
        print(f"[STEP 2] TTS 스킵 (기존 파일 사용): {audio_dir}")
        # 기존 파일에서 duration 정보 재구성
        from mutagen.mp3 import MP3
        audio_infos = []
        for mp3 in sorted(audio_dir.glob("*.mp3")):
            dur = MP3(str(mp3)).info.length
            audio_infos.append({"path": mp3, "duration": dur})
    else:
        print(f"[STEP 2] TTS 음성 생성 ({len(scripts)}개 슬라이드)...")
        audio_infos = generate_all_speeches(scripts, audio_dir)

    # ── STEP 3: 슬라이드 → 이미지 변환 ──
    image_dir = work_dir / "images"
    print("[STEP 3] 슬라이드 → PNG 이미지 변환...")
    image_paths = pptx_to_images_playwright(pptx_path, image_dir)

    if not image_paths:
        print("[ERROR] 이미지 변환 실패!")
        return None

    # ── STEP 4: SRT 자막 생성 ──
    srt_path = work_dir / f"{safe_title}.srt"
    print("[STEP 4] SRT 자막 생성...")
    durations = [a["duration"] for a in audio_infos]
    generate_srt(scripts, durations, srt_path)

    # ── STEP 5: 영상 합성 ──
    # slide_info.json에서 불렛 순차 등장 정보 로드
    slide_info_path = work_dir / "slide_info.json"
    slide_counts = None
    if slide_info_path.exists():
        with open(slide_info_path, "r", encoding="utf-8") as f:
            slide_counts = json.load(f).get("slide_counts")
        print(f"[STEP 5] 불렛 순차 등장: {slide_counts}")

    video_path = work_dir / f"{safe_title}.mp4"
    print("[STEP 5] 영상 합성 (불렛 순차 + 하이라이트)...")
    result = compose_video(image_paths, audio_infos, video_path, slide_counts=slide_counts)

    elapsed = time.time() - start_time

    if result:
        print(f"\n{'='*60}")
        print(f"  파이프라인 완료!")
        print(f"  소요 시간: {elapsed:.1f}초 ({elapsed/60:.1f}분)")
        print(f"  ")
        print(f"  출력 파일:")
        print(f"    PPT:  {pptx_path}")
        print(f"    영상: {video_path}")
        print(f"    자막: {srt_path}")
        print(f"    음성: {audio_dir}/ ({len(audio_infos)}개)")
        print(f"    이미지: {image_dir}/ ({len(image_paths)}장)")
        print(f"{'='*60}\n")
        return video_path
    else:
        print("\n[ERROR] 영상 합성 실패!")
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="온라인 강의 영상 자동화")
    parser.add_argument("input", help="강의 데이터 JSON 파일 경로")
    parser.add_argument("--skip-tts", action="store_true", help="TTS 생성 스킵")
    parser.add_argument("--skip-ppt", action="store_true", help="PPT 생성 스킵")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"파일을 찾을 수 없습니다: {input_path}")
        sys.exit(1)

    run_pipeline(input_path, skip_tts=args.skip_tts, skip_ppt=args.skip_ppt)
