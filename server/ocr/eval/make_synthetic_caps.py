"""데이터셋 문자로 '문자 앱 캡처처럼 생긴' 평가용 이미지를 만든다. 정답 글자를 알고 있으니 CER 을 잴 수 있다.

    python ocr/eval/make_synthetic_caps.py ready.csv caps            (server 폴더에서)
    python ocr/eval/make_synthetic_caps.py ready.csv caps --n 15 --font C:/Windows/Fonts/malgun.ttf

- ready.csv 의 test split 에서 링크 있는 스미싱 n 건 + 정상 n 건을 고른다 (기본 15 + 15 = 30 문자).
- 문자마다 세 장: light(밝은 화면) / dark(다크 모드) / lowq(메신저로 전달돼 절반 크기·JPEG 화질 55).
  → 30 문자 × 3 = 90장, 같은 폴더 옆에 answers.csv(file,text) 를 만든다.
- 줄바꿈은 실제 문자 앱처럼 글자 단위로 끊는다 → 긴 링크가 줄 끝에서 잘리는 경우가 그대로 생긴다.

한계: 그림으로 그린 캡처는 실제 캡처보다 깨끗하다 (밑줄 링크, 미리보기 카드, 알림 배너, 화면 반사 없음).
그래서 이 90장은 '개선 전후 비교'용이고, 서비스 정확도라고 발표하려면 실제 캡처(개인정보 가린 것)로 따로 잰다.
"""
import argparse
import csv
import html
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = [  # 순서대로 있는 것을 쓴다
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 1),
    ("C:/Windows/Fonts/malgun.ttf", 0),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 0),
]
W = 1179  # 아이폰 15 캡처 가로 픽셀
SENDERS = ["010-4821-7730", "+82 10-2931-5584", "1588-0000", "[국제발신] +86 135 2211 0098"]


def font_loader(path: str | None):
    cands = [(path, 0)] if path else FONTS
    for p, idx in cands:
        if p and Path(p).exists():
            return lambda size: ImageFont.truetype(p, size, index=idx)
    sys.exit("한글 글꼴을 찾지 못했습니다. --font 로 .ttf/.ttc 경로를 주세요 (예: C:/Windows/Fonts/malgun.ttf)")


def clean(t: str) -> str:
    t = html.unescape(html.unescape(t)).replace("\\n", "\n").replace("\r", "")
    t = re.sub(r"[\u200b-\u200f\ufeff]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    return "\n".join(x.strip() for x in t.split("\n") if x.strip())


def wrap(text: str, font, maxw: int, d) -> list[str]:
    out = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if d.textlength(cur + ch, font=font) > maxw and cur:
                out.append(cur)
                cur = ch.lstrip()
            else:
                cur += ch
        out.append(cur)
    return out


def render(text: str, sender: str, dark: bool, F) -> Image.Image:
    bg, bub, ink, sub = ((0, 0, 0), (38, 38, 40), (255, 255, 255), (152, 152, 157)) if dark else \
        ((255, 255, 255), (233, 233, 235), (0, 0, 0), (142, 142, 147))
    f, fs = F(51), F(39)
    lines = wrap(text, f, 780, ImageDraw.Draw(Image.new("RGB", (W, 10))))
    lh = 66
    bh = len(lines) * lh + 48
    H = max(2556, 560 + bh + 400)
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    d.text((140, 50), "9:41", font=F(51), fill=ink)
    d.text((W - 260, 50), "5G  87%", font=fs, fill=ink)
    d.ellipse((W / 2 - 70, 190, W / 2 + 70, 330), fill=(160, 160, 165))
    d.text((W / 2, 360), sender, font=fs, fill=ink, anchor="mt")
    d.text((W / 2, 470), "문자 메시지\n오늘 오후 2:41", font=F(33), fill=sub, anchor="ma", align="center")
    y0 = 600
    bw = max(d.textlength(x, font=f) for x in lines) + 64
    d.rounded_rectangle((40, y0, 40 + bw, y0 + bh), radius=54, fill=bub)
    for i, x in enumerate(lines):
        d.text((72, y0 + 24 + i * lh), x, font=f, fill=ink)
    d.rounded_rectangle((40, H - 230, W - 40, H - 120), radius=55, outline=sub, width=3)
    d.text((100, H - 195), "문자 메시지", font=fs, fill=sub)
    return im


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="데이터셋 문자 → 평가용 캡처 이미지 + answers.csv")
    ap.add_argument("dataset", type=Path, help="ready.csv (열: raw, label, split)")
    ap.add_argument("out", type=Path, help="이미지를 저장할 폴더")
    ap.add_argument("--n", type=int, default=15, help="스미싱·정상 각각 몇 건 (기본 15)")
    ap.add_argument("--font", help="한글 글꼴 경로")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args(argv)

    F = font_loader(args.font)
    with args.dataset.open(encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["split"] == "test"]
    has_link = lambda r: any(k in r["raw"] for k in ("http", ".kr", ".com"))  # noqa: E731
    smi = [r for r in rows if r["label"] == "1" and has_link(r) and 40 < len(r["raw"]) < 230]
    nor = [r for r in rows if r["label"] == "0" and 30 < len(r["raw"]) < 230]
    rnd = random.Random(args.seed)
    pick = rnd.sample(smi, args.n) + rnd.sample(nor, args.n)

    args.out.mkdir(parents=True, exist_ok=True)
    answers = []
    for i, r in enumerate(pick):
        text, sender = clean(r["raw"]), rnd.choice(SENDERS)
        for kind in ("light", "dark", "lowq"):
            im = render(text, sender, kind == "dark", F)
            name = f"{i:02d}_{kind}_{r['label']}.png"
            if kind == "lowq":
                im = im.resize((im.width // 2, im.height // 2), Image.BILINEAR)
                name = name.replace(".png", ".jpg")
                im.save(args.out / name, quality=55)
            else:
                im.save(args.out / name)
            answers.append({"file": name, "text": text})
    ans_path = args.out.parent / "answers.csv"
    with ans_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "text"])
        w.writeheader()
        w.writerows(answers)
    print(f"{len(answers)}장 → {args.out}\n정답 → {ans_path}")
    print(f"다음: python ocr/eval/ocr_batch.py {args.out} --answers {ans_path} --compare")
    return 0


if __name__ == "__main__":
    sys.exit(main())
