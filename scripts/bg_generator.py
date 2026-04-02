"""DALL-E로 슬라이드별 배경 일러스트 자동 생성"""
import os
import requests
from pathlib import Path
from openai import OpenAI

# config.py에서 이미 .env 로드됨
from config import BASE_DIR

client = OpenAI()  # OPENAI_API_KEY 환경변수 사용


def generate_bg_image(slide_title: str, slide_context: str, output_path: Path,
                      style: str = "service_management") -> Path:
    """
    슬라이드 주제에 맞는 배경 일러스트 생성.
    style: 학과/분위기 스타일 프리셋
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 스타일 프리셋
    style_prompts = {
        "service_management": (
            "Clean, modern flat illustration style with soft gradients. "
            "Professional business/service management theme. "
            "Muted navy and purple tones with subtle accents. "
            "Abstract geometric shapes, minimal icons related to business analytics, "
            "customer service, data charts, and professional settings. "
            "Dark background (#1a1a2e). No text. No words. No letters. "
            "Subtle, decorative background suitable for overlaying text on top. "
            "Korean university lecture aesthetic."
        ),
    }

    base_style = style_prompts.get(style, style_prompts["service_management"])

    prompt = (
        f"{base_style} "
        f"Theme: {slide_title}. Context: {slide_context[:100]}. "
        f"Wide 16:9 aspect ratio. Semi-transparent decorative elements. "
        f"The illustration should be subtle enough to serve as a background."
    )

    try:
        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            size="1792x1024",
            quality="standard",
            n=1
        )

        image_url = response.data[0].url

        # 이미지 다운로드
        img_data = requests.get(image_url).content
        with open(output_path, "wb") as f:
            f.write(img_data)

        print(f"[BG] {output_path.name} - {slide_title}")
        return output_path

    except Exception as e:
        print(f"[BG] 생성 실패 ({slide_title}): {e}")
        return None


def generate_all_backgrounds(lecture_data: dict, output_dir: Path) -> list[Path]:
    """
    강의 데이터에서 슬라이드별 배경 이미지 일괄 생성.
    타이틀/엔딩용 + 본문 슬라이드별 1장씩.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    backgrounds = []

    # 타이틀 배경
    title_bg = generate_bg_image(
        lecture_data["title"],
        lecture_data.get("subtitle", ""),
        output_dir / "bg_000_title.png"
    )
    backgrounds.append(title_bg)

    # 본문 슬라이드별 배경
    for i, slide in enumerate(lecture_data["slides"]):
        bg = generate_bg_image(
            slide["title"],
            " ".join(slide.get("bullets", [])),
            output_dir / f"bg_{i+1:03d}.png"
        )
        backgrounds.append(bg)

    # 엔딩 배경 (타이틀과 동일)
    backgrounds.append(title_bg)

    print(f"[BG] 전체 {len(backgrounds)}장 배경 생성 완료")
    return backgrounds


if __name__ == "__main__":
    # 테스트
    from config import OUTPUT_DIR
    test_bg = generate_bg_image(
        "항공사고 전후 소비자 감정 변화",
        "보호동기 이론 관점에서 본 빅데이터 분석",
        OUTPUT_DIR / "test" / "test_bg.png"
    )
    print(f"테스트: {test_bg}")
