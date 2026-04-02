"""PPT 슬라이드를 개별 PNG 이미지로 변환 (PowerPoint COM 사용)"""
import time
from pathlib import Path

from config import SLIDE_WIDTH_PX, SLIDE_HEIGHT_PX


def pptx_to_images_playwright(pptx_path: Path, output_dir: Path) -> list[Path]:
    """PPT → 개별 PNG 이미지 변환 (PowerPoint COM 우선)"""
    pptx_path = Path(pptx_path).resolve()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    return _convert_with_powerpoint_com(pptx_path, output_dir)


def _convert_with_powerpoint_com(pptx_path: Path, output_dir: Path) -> list[Path]:
    """PowerPoint COM으로 슬라이드를 고품질 PNG로 내보내기"""
    import win32com.client

    app = win32com.client.Dispatch("PowerPoint.Application")
    app.DisplayAlerts = False

    try:
        prs = app.Presentations.Open(
            str(pptx_path),
            ReadOnly=True,
            Untitled=False,
            WithWindow=False
        )

        images = []
        for i, slide in enumerate(prs.Slides):
            img_path = output_dir / f"slide_{i:03d}.png"
            slide.Export(str(img_path.resolve()), "PNG", SLIDE_WIDTH_PX, SLIDE_HEIGHT_PX)
            images.append(img_path)

        prs.Close()
        print(f"[IMG] PowerPoint COM -> {len(images)}장 PNG (고품질)")
        return images

    except Exception as e:
        print(f"[IMG] PowerPoint COM 에러: {e}")
        return []
    finally:
        app.Quit()


if __name__ == "__main__":
    from config import OUTPUT_DIR
    test_pptx = OUTPUT_DIR / "test" / "test.pptx"
    if test_pptx.exists():
        imgs = pptx_to_images_playwright(test_pptx, OUTPUT_DIR / "test" / "images")
        print(f"결과: {[str(p) for p in imgs]}")
