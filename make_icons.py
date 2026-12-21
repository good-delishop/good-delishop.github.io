"""사이트 아이콘·기본 공유 이미지 생성 (한 번만 실행, 디자인 바꿀 때 다시 실행).
실행: .venv/bin/python make_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
NAVY, RED, WHITE = (20, 33, 61), (230, 57, 70), (255, 255, 255)


def icon(size, rounded=True):
    """남색 바탕 + 흰색 '한' + 빨간 점(실시간 소식 느낌)."""
    S = 512  # 크게 그린 뒤 축소해 선명하게
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=112, fill=NAVY)
    else:
        d.rectangle([0, 0, S, S], fill=NAVY)
    f = ImageFont.truetype(FONT, 330, index=14)  # ExtraBold
    bbox = d.textbbox((0, 0), "한", font=f)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((S - w) / 2 - bbox[0] - 14, (S - h) / 2 - bbox[1] + 10), "한", font=f, fill=WHITE)
    d.ellipse([S - 150, 62, S - 62, 150], fill=RED)  # 오른쪽 위 빨간 점
    return img.resize((size, size), Image.LANCZOS)


def og_image():
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.ellipse([W - 380, -200, W + 200, 380], fill=(36, 52, 88))
    img.paste(icon(150), (80, 90), icon(150))
    f1 = ImageFont.truetype(FONT, 96, index=14)
    f2 = ImageFont.truetype(FONT, 40, index=2)
    d.text((80, 290), "스포츠 ", font=f1, fill=WHITE)
    x = 80 + d.textlength("스포츠 ", font=f1)
    d.text((x, 290), "한눈정리", font=f1, fill=RED)
    d.text((80, 430), "오늘의 스포츠 이슈 · 종목별 경기 일정 · 이적·계약 소식", font=f2, fill=(220, 224, 232))
    d.text((80, 495), "축구 · 야구 · 농구 · 배구", font=f2, fill=(160, 170, 190))
    return img


def main():
    (ROOT / "images").mkdir(exist_ok=True)
    icon(32).save(ROOT / "favicon-32.png")
    icon(48).save(ROOT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    icon(180, rounded=False).convert("RGB").save(ROOT / "apple-touch-icon.png")
    icon(192).save(ROOT / "icon-192.png")
    icon(512).save(ROOT / "icon-512.png")
    og_image().save(ROOT / "images" / "og-default.png", optimize=True)
    print("아이콘 생성 완료")


if __name__ == "__main__":
    main()
