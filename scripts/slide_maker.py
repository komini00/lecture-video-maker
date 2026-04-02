"""슬라이드별 PPT 생성 — 다크 테마 카드 UI + 불렛 순차 등장 + 배경 일러스트"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pathlib import Path
import json

from config import (
    SLIDE_BG_COLOR, ACCENT_COLOR, TEXT_COLOR, SUB_TEXT_COLOR, OUTPUT_DIR
)


def hex_to_rgb(hex_str: str) -> RGBColor:
    return RGBColor(int(hex_str[:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))


def add_rounded_rect(slide, left, top, width, height, fill_hex, alpha=None):
    shape = slide.shapes.add_shape(5, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = hex_to_rgb(fill_hex)
    if alpha is not None:
        shape.fill.fore_color.brightness = 0
    shape.line.fill.background()
    return shape


def add_text_box(slide, left, top, width, height, text, font_size=18,
                 color_hex=TEXT_COLOR, bold=False, alignment=PP_ALIGN.LEFT):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    tf.clear()
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = hex_to_rgb(color_hex)
    p.font.bold = bold
    p.alignment = alignment
    p.font.name = "맑은 고딕"
    return txBox


def _set_slide_bg(slide, bg_image_path: Path = None):
    """슬라이드 배경 설정 — 이미지 있으면 배경 이미지 + 반투명 오버레이"""
    if bg_image_path and Path(bg_image_path).exists():
        # 배경 이미지 삽입 (전체 크기)
        slide.shapes.add_picture(
            str(bg_image_path),
            Emu(0), Emu(0),
            Inches(13.333), Inches(7.5)
        )
        # 반투명 다크 오버레이 (텍스트 가독성 확보)
        overlay = slide.shapes.add_shape(
            1,  # MSO_SHAPE.RECTANGLE
            Emu(0), Emu(0),
            Inches(13.333), Inches(7.5)
        )
        overlay.fill.solid()
        overlay.fill.fore_color.rgb = hex_to_rgb("0a0a1a")
        # 투명도 설정 via XML
        from pptx.oxml.ns import qn
        from lxml import etree
        spPr = overlay._element.find(qn('p:spPr'))
        if spPr is not None:
            solidFill = spPr.find(qn('a:solidFill'))
            if solidFill is not None:
                color_elem = solidFill.find(qn('a:srgbClr'))
                if color_elem is not None:
                    alpha_elem = etree.SubElement(color_elem, qn('a:alpha'))
                    alpha_elem.set('val', '70000')  # 70% 불투명
        overlay.line.fill.background()
    else:
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = hex_to_rgb(SLIDE_BG_COLOR)


def build_title_slide(prs, title: str, subtitle: str = "", bg_image: Path = None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_slide_bg(slide, bg_image)
    add_rounded_rect(slide, Emu(0), Inches(3.2), Inches(13.33), Inches(0.06), ACCENT_COLOR)
    add_text_box(slide, Inches(1), Inches(1.5), Inches(11), Inches(1.5),
                 title, font_size=44, bold=True, alignment=PP_ALIGN.CENTER)
    if subtitle:
        add_text_box(slide, Inches(1), Inches(3.6), Inches(11), Inches(1),
                     subtitle, font_size=22, color_hex=SUB_TEXT_COLOR, alignment=PP_ALIGN.CENTER)
    return slide


def _build_content_base(slide, title: str, slide_num: int = 0, bg_image: Path = None):
    _set_slide_bg(slide, bg_image)
    add_rounded_rect(slide, Emu(0), Emu(0), Inches(13.33), Inches(0.05), ACCENT_COLOR)
    if slide_num > 0:
        add_text_box(slide, Inches(0.5), Inches(0.3), Inches(1), Inches(0.5),
                     f"{slide_num:02d}", font_size=14, color_hex=ACCENT_COLOR, bold=True)
    add_text_box(slide, Inches(0.8), Inches(0.5), Inches(11), Inches(0.8),
                 title, font_size=32, bold=True)
    add_rounded_rect(slide, Inches(0.8), Inches(1.4), Inches(2), Inches(0.04), ACCENT_COLOR)


def _add_bullets(slide, bullets: list[str], visible_count: int, highlight_idx: int = -1):
    """
    불렛 항목 추가.
    visible_count: 보이는 불렛 수
    highlight_idx: 현재 강조할 불렛 인덱스 (가장 최근 등장한 것)
    """
    card_top = Inches(1.8)
    card_height = Inches(0.7)
    card_gap = Inches(0.15)

    for i, bullet in enumerate(bullets):
        y = card_top + i * (card_height + card_gap)
        if y + card_height > Inches(7.2):
            break

        if i < visible_count:
            is_highlighted = (i == visible_count - 1)  # 가장 최근 등장 항목
            if is_highlighted:
                # 하이라이트 카드 — 밝은 배경 + 액센트 왼쪽 바
                add_rounded_rect(slide, Inches(0.8), y, Inches(11.5), card_height, "1e2d50")
                # 왼쪽 액센트 바
                add_rounded_rect(slide, Inches(0.8), y, Inches(0.06), card_height, ACCENT_COLOR)
            else:
                # 기존 등장 카드 — 일반
                add_rounded_rect(slide, Inches(0.8), y, Inches(11.5), card_height, "16213e")

            add_text_box(slide, Inches(1.0), y + Inches(0.1), Inches(0.4), Inches(0.5),
                         "▸", font_size=18,
                         color_hex=ACCENT_COLOR if is_highlighted else "666666",
                         bold=True)
            add_text_box(slide, Inches(1.5), y + Inches(0.1), Inches(10.5), card_height - Inches(0.1),
                         bullet, font_size=20,
                         color_hex="ffffff" if is_highlighted else "aaaaaa")
        else:
            # 미등장 카드
            add_rounded_rect(slide, Inches(0.8), y, Inches(11.5), card_height, "111a33")


def build_progressive_slides(prs, title: str, bullets: list[str],
                              slide_num: int = 0, bg_image: Path = None):
    slides = []
    for visible in range(1, len(bullets) + 1):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        _build_content_base(slide, title, slide_num, bg_image)
        _add_bullets(slide, bullets, visible)
        slides.append(slide)
    return slides


def build_closing_slide(prs, title: str = "감사합니다", subtitle: str = "", bg_image: Path = None):
    return build_title_slide(prs, title, subtitle, bg_image)


def create_presentation(lecture_data: dict, output_path: Path,
                        bg_images: list[Path] = None) -> Path:
    """
    bg_images: [타이틀배경, 슬라이드1배경, ..., 엔딩배경] 또는 None
    """
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    title_bg = bg_images[0] if bg_images else None
    ending_bg = bg_images[-1] if bg_images else None

    # 타이틀
    build_title_slide(prs, lecture_data["title"], lecture_data.get("subtitle", ""), title_bg)

    # 본문
    slide_counts = []
    for i, s in enumerate(lecture_data["slides"], 1):
        bg = bg_images[i] if bg_images and i < len(bg_images) else None
        bullets = s["bullets"]
        build_progressive_slides(prs, s["title"], bullets, slide_num=i, bg_image=bg)
        slide_counts.append(len(bullets))

    # 엔딩
    build_closing_slide(prs, bg_image=ending_bg)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))

    # slide_counts 저장
    info_path = output_path.parent / "slide_info.json"
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump({"slide_counts": slide_counts}, f)

    total_ppt = 1 + sum(slide_counts) + 1
    print(f"[PPT] {len(lecture_data['slides'])}개 -> {total_ppt}장 (불렛순차 + 하이라이트 + 배경)")
    return output_path
