import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTLAR = [
    ("/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf", 0),
    ("/System/Library/Fonts/Noteworthy.ttc", 0),
    ("/System/Library/Fonts/MarkerFelt.ttc", 0),
    ("/System/Library/Fonts/Supplemental/Chalkboard.ttc", 0),
]

VAKALAR = [
    ("2(x+3) = 10", "coz", ["2x + 3 = 10", "2x = 7", "x = 3.5"], 1, "MR10"),
    ("2x + 5 = 11", "coz", ["2x = 11 + 5", "2x = 16", "x = 8"], 1, "MR14"),
    ("(x+3)^2 - x^2", "sadelestir", ["= x^2 + 9 - x^2", "= 9"], 1, "MR01"),
    ("-2x < 6", "coz", ["x < -3"], 1, "MR17"),
    ("x^2 = 16", "coz", ["x = 4"], 1, "MR18"),
    ("3(x - 2) = 2x + 5", "coz", ["3x - 6 = 2x + 5", "3x - 2x = 5 + 6", "x = 11"], None, None),
    ("5 - (x + 2) = 1", "coz", ["5 - x + 2 = 1", "7 - x = 1", "x = 6"], 1, "MR09"),
    ("4x = 12", "coz", ["x = 12 - 4", "x = 8"], 1, "MR15"),
    ("2^3 * 2^2", "sadelestir", ["= 2^6", "= 64"], 1, "MR03"),
    ("(x+1)/x", "sadelestir", ["= 1"], 1, "MR13"),
]

def parcala(s: str):
    s = s.replace("*", "·")
    out, i = [], 0
    while i < len(s):
        if s[i] == "^":
            i += 1
            if i < len(s) and s[i] == "(":
                j = s.index(")", i)
                out += [(c, True) for c in s[i + 1:j]]
                i = j + 1
            else:
                out.append((s[i], True))
                i += 1
        else:
            out.append((s[i], False))
            i += 1
    return out


def kagit(soru, satirlar, font_yolu, tohum, zemin="kare", bulanik=0.0):
    rnd = random.Random(tohum)
    W, H = 1100, 160 + 120 * (len(satirlar) + 1)
    img = Image.new("RGB", (W, H), (250, 249, 245))
    d = ImageDraw.Draw(img)
    if zemin == "kare":
        for x in range(0, W, 36):
            d.line([(x, 0), (x, H)], fill=(205, 215, 228), width=1)
        for y in range(0, H, 36):
            d.line([(0, y), (W, y)], fill=(205, 215, 228), width=1)
    elif zemin == "cizgi":
        for y in range(60, H, 60):
            d.line([(0, y), (W, y)], fill=(190, 205, 225), width=1)
    kutular = []
    y = 60
    for i, metin in enumerate([soru] + satirlar):
        boy = rnd.randint(54, 64)
        font = ImageFont.truetype(font_yolu, boy)
        kucuk = ImageFont.truetype(font_yolu, int(boy * 0.6))
        x = 70 + rnd.randint(-10, 30)
        katman = Image.new("RGBA", (W, 140), (0, 0, 0, 0))
        kd = ImageDraw.Draw(katman)
        cx = x
        for ch, ust in parcala(metin):
            if ch == " ":
                cx += boy * 0.28
                continue
            f, dy = (kucuk, -boy * 0.25) if ust else (font, 0)
            if ch == "-":
                w = boy * 0.42
                yy = 30 + boy * (0.62 if not ust else 0.25) + rnd.randint(-2, 2)
                kd.line([(cx + 3, yy), (cx + w, yy + rnd.uniform(-2, 2))], fill=(25, 35, 70, 255), width=max(3, boy // 14))
                cx += w + 8
                continue
            kd.text((cx, 30 + dy + rnd.randint(-3, 3)), ch, font=f, fill=(25, 35, 70, 255))
            cx += kd.textlength(ch, font=f) + rnd.uniform(-1.5, 2.5)
        katman = katman.rotate(rnd.uniform(-1.8, 1.8), resample=Image.BICUBIC, center=(x, 70))
        img.paste(katman, (0, y - 30), katman)
        kutular.append([x, y, int(cx), y + boy + 20])
        y += 120
    if bulanik:
        img = img.filter(ImageFilter.GaussianBlur(bulanik))
    return img, kutular


def main(cikti: Path):
    cikti.mkdir(parents=True, exist_ok=True)
    etiket = []
    for i, (soru, mod, satirlar, hata, kural) in enumerate(VAKALAR):
        font_yolu, _ = FONTLAR[i % len(FONTLAR)]
        img, kutular = kagit(soru, satirlar, font_yolu, tohum=i, zemin=["kare", "cizgi", "duz"][i % 3])
        ad = f"k{i:02d}.jpg"
        img.save(cikti / ad, quality=88)
        etiket.append({"dosya": ad, "soru": soru, "mod": mod, "satirlar": satirlar,
                       "ilk_hata": hata, "kural": kural, "font": Path(font_yolu).stem})
    (cikti / "etiketler.json").write_text(json.dumps(etiket, ensure_ascii=False, indent=1))
    print(f"{len(etiket)} kâğıt → {cikti}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "sentetik")
