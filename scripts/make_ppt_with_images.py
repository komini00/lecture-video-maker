"""범용 PPT 생성기 — 사용자 이미지 삽입 지원 (다크 테마 카드 UI)

사용법:
    python make_ppt_with_images.py input.json --images-dir ./images --output ./output/강의.pptx

입력 JSON 형식:
{
    "title": "강의 제목",
    "subtitle": "부제목 (선택)",
    "slides": [
        {
            "title": "슬라이드 제목",
            "bullets": ["항목1", "항목2"],
            "script": "나레이션 대본...",
            "image": "사진파일명.png"   ← 선택: images-dir 내 파일명
        }
    ]
}

image 필드가 있으면 좌측 불렛 + 우측 이미지 레이아웃,
없으면 전폭 불렛 카드 레이아웃.
"""
import json
import argparse
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

# ── 디자인 상수 ──
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
BG_COLOR = RGBColor(0x1a, 0x1a, 0x2e)
ACCENT = RGBColor(0xe9, 0x45, 0x60)
WHITE = RGBColor(0xff, 0xff, 0xff)
LIGHT_GRAY = RGBColor(0xb0, 0xb0, 0xb0)
CARD_BG = RGBColor(0x16, 0x21, 0x3e)
HIGHLIGHT_BG = RGBColor(0x1e, 0x2d, 0x50)


def set_slide_bg(slide, color=BG_COLOR):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text_box(slide, left, top, width, height, text, font_size=18,
                 bold=False, color=WHITE, alignment=PP_ALIGN.LEFT):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.bold = bold
    p.font.color.rgb = color
    p.font.name = "맑은 고딕"
    p.alignment = alignment
    return txBox


def add_card(slide, left, top, width, height, text, font_size=16,
             bg_color=CARD_BG, text_color=WHITE, accent=True):
    shape = slide.shapes.add_shape(1, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = bg_color
    shape.line.fill.background()
    if accent:
        bar = slide.shapes.add_shape(1, left, top, Inches(0.08), height)
        bar.fill.solid()
        bar.fill.fore_color.rgb = ACCENT
        bar.line.fill.background()
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.25)
    tf.margin_top = Inches(0.1)
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = text_color
    p.font.name = "맑은 고딕"
    return shape


def make_title_slide(prs, data):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)
    add_text_box(slide, Inches(1), Inches(2.2), Inches(11), Inches(1.5),
                 data["title"], font_size=44, bold=True, alignment=PP_ALIGN.CENTER)
    if data.get("subtitle"):
        add_text_box(slide, Inches(1), Inches(3.8), Inches(11), Inches(1),
                     data["subtitle"], font_size=24, color=LIGHT_GRAY,
                     alignment=PP_ALIGN.CENTER)
    line = slide.shapes.add_shape(1, Inches(5), Inches(3.5), Inches(3.3), Inches(0.06))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()


def make_content_slide(prs, slide_data, images_dir=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)

    title = slide_data["title"]
    bullets = slide_data.get("bullets", [])
    image_name = slide_data.get("image")

    # Title
    add_text_box(slide, Inches(0.7), Inches(0.3), Inches(11.5), Inches(0.8),
                 title, font_size=30, bold=True)
    line = slide.shapes.add_shape(1, Inches(0.7), Inches(1.1), Inches(2.5), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()

    # 이미지가 지정되어 있고 실제 파일이 존재하면 좌불렛+우이미지
    img_path = None
    if image_name and images_dir:
        img_path = Path(images_dir) / image_name
        if not img_path.exists():
            img_path = None

    if img_path:
        y = Inches(1.5)
        for b in bullets:
            add_card(slide, Inches(0.7), y, Inches(5.5), Inches(0.55),
                     f"  {b}", font_size=14)
            y += Inches(0.65)
        slide.shapes.add_picture(str(img_path),
                                 Inches(6.8), Inches(1.5),
                                 Inches(5.8), Inches(4.5))
    else:
        y = Inches(1.5)
        for b in bullets:
            add_card(slide, Inches(0.7), y, Inches(11.5), Inches(0.6),
                     f"  {b}", font_size=16)
            y += Inches(0.72)


def make_closing_slide(prs, text="감사합니다"):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)
    add_text_box(slide, Inches(1), Inches(3), Inches(11), Inches(1.5),
                 text, font_size=44, bold=True, alignment=PP_ALIGN.CENTER)


def create_ppt(input_json: str, images_dir: str = None, output_path: str = None):
    with open(input_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not output_path:
        output_path = Path(input_json).with_suffix(".pptx")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    # Title slide
    make_title_slide(prs, data)

    # Content slides
    for sd in data["slides"]:
        make_content_slide(prs, sd, images_dir)

    # Closing slide
    make_closing_slide(prs)

    prs.save(str(output_path))
    total = len(prs.slides)
    print(f"[PPT] 저장: {output_path}")
    print(f"[PPT] 슬라이드: {total}장 (표지 1 + 본문 {len(data['slides'])} + 엔딩 1)")
    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="강의 PPT 생성 (이미지 삽입 지원)")
    parser.add_argument("input", help="강의 데이터 JSON 파일")
    parser.add_argument("--images-dir", help="이미지 폴더 경로")
    parser.add_argument("--output", help="출력 PPTX 경로")
    args = parser.parse_args()

    create_ppt(args.input, args.images_dir, args.output)
