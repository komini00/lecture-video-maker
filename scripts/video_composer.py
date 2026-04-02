"""슬라이드 이미지 + 음성 -> MP4 영상 합성 (오디오 포맷 통일)"""
import subprocess
import tempfile
import shutil
from pathlib import Path

from config import (
    FFMPEG_PATH, VIDEO_FPS, VIDEO_CODEC, AUDIO_CODEC,
    SLIDE_WIDTH_PX, SLIDE_HEIGHT_PX
)

TITLE_DURATION = 3.0
ENDING_DURATION = 3.0
BUFFER = 0.5

# 오디오 포맷 통일 (모든 세그먼트 동일해야 concat 가능)
AUDIO_RATE = 44100
AUDIO_CHANNELS = 1  # mono (ElevenLabs 출력이 mono)


def _ffmpeg(cmd, timeout=180):
    result = subprocess.run(cmd, capture_output=True, timeout=timeout,
                            encoding='utf-8', errors='replace')
    if result.returncode != 0:
        print(f"[FFMPEG ERROR] {result.stderr[-300:]}" if result.stderr else "")
    return result.returncode == 0


def _make_segment_with_audio(img_path: Path, audio_path, duration: float,
                              out_path: Path, zoom=True) -> bool:
    """이미지 + 오디오(또는 무음) → 하나의 MP4 세그먼트"""
    total_frames = int(duration * VIDEO_FPS)

    if zoom and total_frames > 10:
        vf = (f"zoompan=z='1.0+0.03*on/{total_frames}':"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
              f"d={total_frames}:s={SLIDE_WIDTH_PX}x{SLIDE_HEIGHT_PX}:fps={VIDEO_FPS},"
              f"format=yuv420p")
    else:
        vf = f"scale={SLIDE_WIDTH_PX}:{SLIDE_HEIGHT_PX},format=yuv420p"

    if audio_path:
        # 이미지 + 실제 오디오
        cmd = [
            FFMPEG_PATH, "-y",
            "-loop", "1", "-i", str(img_path),
            "-i", str(audio_path),
            "-vf", vf,
            "-c:v", VIDEO_CODEC, "-tune", "stillimage",
            "-r", str(VIDEO_FPS),
            "-c:a", AUDIO_CODEC, "-b:a", "192k",
            "-ac", str(AUDIO_CHANNELS), "-ar", str(AUDIO_RATE),
            "-t", str(duration),
            "-shortest",
            str(out_path)
        ]
    else:
        # 이미지 + 무음 (포맷 통일)
        cmd = [
            FFMPEG_PATH, "-y",
            "-loop", "1", "-i", str(img_path),
            "-f", "lavfi", "-i",
            f"anullsrc=r={AUDIO_RATE}:cl={'mono' if AUDIO_CHANNELS == 1 else 'stereo'}",
            "-vf", vf,
            "-c:v", VIDEO_CODEC, "-tune", "stillimage",
            "-r", str(VIDEO_FPS),
            "-c:a", AUDIO_CODEC, "-b:a", "192k",
            "-ac", str(AUDIO_CHANNELS), "-ar", str(AUDIO_RATE),
            "-t", str(duration),
            str(out_path)
        ]
    return _ffmpeg(cmd)


def _make_slideshow_with_audio(img_paths: list, audio_path, total_dur: float,
                                out_path: Path, temp: Path, seg_idx: int) -> bool:
    """여러 불렛 이미지를 순차 표시 + 하나의 오디오 → MP4"""
    count = len(img_paths)
    per_bullet = total_dur / count

    # 1) 각 불렛 이미지 → 무음 영상 조각 (동일 코덱/해상도)
    bullet_vids = []
    for b_i, b_img in enumerate(img_paths):
        bv = temp / f"bv_{seg_idx:03d}_{b_i:02d}.mp4"
        total_frames = int(per_bullet * VIDEO_FPS)
        if total_frames > 10:
            vf = (f"zoompan=z='1.0+0.03*on/{total_frames}':"
                  f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                  f"d={total_frames}:s={SLIDE_WIDTH_PX}x{SLIDE_HEIGHT_PX}:fps={VIDEO_FPS},"
                  f"format=yuv420p")
        else:
            vf = f"scale={SLIDE_WIDTH_PX}:{SLIDE_HEIGHT_PX},format=yuv420p"

        cmd = [
            FFMPEG_PATH, "-y",
            "-loop", "1", "-i", str(b_img),
            "-vf", vf,
            "-c:v", VIDEO_CODEC, "-tune", "stillimage",
            "-r", str(VIDEO_FPS),
            "-t", str(per_bullet),
            "-an",
            str(bv)
        ]
        _ffmpeg(cmd)
        bullet_vids.append(bv)

    # 2) 불렛 영상들 이어붙이기 (영상만)
    concat_txt = temp / f"bc_{seg_idx:03d}.txt"
    with open(concat_txt, "w") as f:
        for bv in bullet_vids:
            f.write(f"file '{bv}'\n")

    vid_only = temp / f"vo_{seg_idx:03d}.mp4"
    _ffmpeg([
        FFMPEG_PATH, "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        str(vid_only)
    ])

    # 3) 영상 + 오디오 합성 (포맷 통일)
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(vid_only),
        "-i", str(audio_path),
        "-c:v", "copy",
        "-c:a", AUDIO_CODEC, "-b:a", "192k",
        "-ac", str(AUDIO_CHANNELS), "-ar", str(AUDIO_RATE),
        "-shortest",
        str(out_path)
    ]
    return _ffmpeg(cmd)


def compose_video(
    image_paths: list[Path],
    audio_paths: list[dict],
    output_path: Path,
    slide_counts: list[int] = None,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not slide_counts:
        slide_counts = [1] * len(audio_paths)

    temp = Path(tempfile.mkdtemp())
    segments = []
    img_idx = 0
    seg_idx = 0

    # ── 타이틀 (무음 3초) ──
    seg = temp / f"s_{seg_idx:03d}.mp4"
    _make_segment_with_audio(image_paths[img_idx], None, TITLE_DURATION, seg)
    segments.append(seg)
    img_idx += 1
    seg_idx += 1
    print(f"[VIDEO] 타이틀 - {TITLE_DURATION:.1f}s")

    # ── 본문 슬라이드 ──
    for slide_i, count in enumerate(slide_counts):
        bullet_imgs = image_paths[img_idx:img_idx + count]
        img_idx += count

        if slide_i < len(audio_paths):
            audio_dur = audio_paths[slide_i]["duration"]
            audio_file = audio_paths[slide_i]["path"]
            total_dur = audio_dur + BUFFER

            seg = temp / f"s_{seg_idx:03d}.mp4"

            if count == 1:
                # 불렛 없이 단일 이미지
                _make_segment_with_audio(bullet_imgs[0], audio_file, total_dur, seg)
            else:
                # 불렛 순차 등장
                _make_slideshow_with_audio(
                    bullet_imgs, audio_file, total_dur, seg, temp, seg_idx
                )

            segments.append(seg)
            print(f"[VIDEO] 슬라이드 {slide_i+1} - {total_dur:.1f}s ({count}장 불렛)")
        else:
            seg = temp / f"s_{seg_idx:03d}.mp4"
            _make_segment_with_audio(bullet_imgs[-1], None, 3.0, seg)
            segments.append(seg)

        seg_idx += 1

    # ── 엔딩 ──
    if img_idx < len(image_paths):
        seg = temp / f"s_{seg_idx:03d}.mp4"
        _make_segment_with_audio(image_paths[img_idx], None, ENDING_DURATION, seg)
        segments.append(seg)
        print(f"[VIDEO] 엔딩 - {ENDING_DURATION:.1f}s")

    # ── 전체 합치기 (모든 세그먼트 동일 포맷이므로 concat 안전) ──
    concat_list = temp / "final.txt"
    with open(concat_list, "w") as f:
        for seg in segments:
            f.write(f"file '{seg}'\n")

    ok = _ffmpeg([
        FFMPEG_PATH, "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        str(output_path)
    ], timeout=300)

    shutil.rmtree(temp, ignore_errors=True)

    if ok:
        print(f"[VIDEO] 완성: {output_path}")
    return output_path if ok else None
