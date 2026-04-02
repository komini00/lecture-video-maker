"""대본 텍스트 → SRT 자막 파일 생성"""
from pathlib import Path


def seconds_to_srt_time(seconds: float) -> str:
    """초 → SRT 시간 형식 (HH:MM:SS,mmm)"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def generate_srt(scripts: list[str], durations: list[float], output_path: Path) -> Path:
    """
    슬라이드별 대본 + 음성 길이로 SRT 자막 생성.

    scripts: 슬라이드별 대본 텍스트
    durations: 슬라이드별 음성 길이(초)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    srt_lines = []
    current_time = 3.0  # 타이틀 슬라이드 이후 시작
    idx = 1

    for script, dur in zip(scripts, durations):
        if not script.strip():
            current_time += dur + 0.5
            continue

        # 긴 대본은 여러 자막으로 분할 (40자 기준)
        chunks = split_text_for_subtitle(script, max_chars=40)
        chunk_dur = dur / len(chunks) if chunks else dur

        for chunk in chunks:
            start = seconds_to_srt_time(current_time)
            end = seconds_to_srt_time(current_time + chunk_dur)

            srt_lines.append(f"{idx}")
            srt_lines.append(f"{start} --> {end}")
            srt_lines.append(chunk)
            srt_lines.append("")

            current_time += chunk_dur
            idx += 1

        current_time += 0.5  # 슬라이드 간 여유

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(srt_lines))

    print(f"[SRT] 자막 생성: {output_path} ({idx-1}개 항목)")
    return output_path


def split_text_for_subtitle(text: str, max_chars: int = 40) -> list[str]:
    """자막용으로 텍스트를 적절한 길이로 분할"""
    if len(text) <= max_chars:
        return [text]

    chunks = []
    # 문장 단위로 먼저 분할
    sentences = text.replace(". ", ".\n").replace("? ", "?\n").replace("! ", "!\n").split("\n")

    current = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(current) + len(sent) + 1 <= max_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
            # 문장 자체가 너무 길면 강제 분할
            while len(sent) > max_chars:
                # 쉼표나 조사 위치에서 분할
                split_pos = max_chars
                for delim in [", ", "는 ", "을 ", "를 ", "에 ", "가 ", "의 ", "로 "]:
                    pos = sent[:max_chars].rfind(delim)
                    if pos > max_chars // 2:
                        split_pos = pos + len(delim)
                        break
                chunks.append(sent[:split_pos].strip())
                sent = sent[split_pos:].strip()
            current = sent

    if current:
        chunks.append(current)

    return chunks if chunks else [text]


if __name__ == "__main__":
    # 테스트
    scripts = [
        "안녕하세요. 이번 강의에서는 AI를 활용한 온라인 강의 자동화에 대해 알아보겠습니다.",
        "첫 번째로, 파이프라인의 전체 구조를 살펴보겠습니다. 원고에서 시작하여 최종 영상까지 자동으로 처리됩니다.",
    ]
    durations = [5.0, 8.0]
    from config import OUTPUT_DIR
    generate_srt(scripts, durations, OUTPUT_DIR / "test" / "test.srt")
