from __future__ import annotations

import argparse
import io
import json
import statistics
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))

from PIL import Image, ImageFilter, ImageEnhance

from adim import reader
from adim.parse import parse_line, ParseError
from adim.servis import analiz


def ayni_satir(a: str, b: str, mod: str) -> bool:
    try:
        la, lb = parse_line(a, mod), parse_line(b, mod)
    except ParseError:
        return a.replace(" ", "") == b.replace(" ", "")
    imza = lambda ls: [(l.kind, l.rel, tuple(l.parts)) for l in ls]
    return imza(la) == imza(lb)


def _parlama(img):
    from PIL import ImageDraw
    w, h = img.size
    maske = Image.new("L", img.size, 0)
    r = int(min(w, h) * 0.22)
    ImageDraw.Draw(maske).ellipse([w * .2 - r, h * .45 - r, w * .2 + r, h * .45 + r], fill=235)
    maske = maske.filter(ImageFilter.GaussianBlur(r * .45))
    return Image.composite(Image.new("RGB", img.size, (255, 255, 252)), img, maske)


def _kursun(img):
    return Image.blend(img, Image.new("RGB", img.size, (238, 236, 230)), 0.62).filter(ImageFilter.GaussianBlur(0.6))


def _perspektif(img):
    w, h = img.size
    k = 0.09 * w
    kaynak = [(k, 0), (w - k, 0), (w, h), (0, h)]
    hedef = [(0, 0), (w, 0), (w, h), (0, h)]
    import numpy as np
    A = []
    for (x, y), (u, v) in zip(hedef, kaynak):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    c = np.linalg.solve(np.array(A, float), np.array([p for pt in kaynak for p in pt], float))
    return img.transform(img.size, Image.PERSPECTIVE, tuple(c), Image.BICUBIC, fillcolor=(235, 233, 228))


def _kirisik(img):
    import math
    w, h = img.size
    out = Image.new("RGB", img.size, (235, 233, 228))
    for x0 in range(0, w, 4):
        dy = int(9 * math.sin(x0 / w * 2 * math.pi * 2.3))
        out.paste(img.crop((x0, 0, x0 + 4, h)), (x0, dy))
    golge = Image.new("L", img.size, 0)
    from PIL import ImageDraw
    ImageDraw.Draw(golge).line([(w * .62, 0), (w * .48, h)], fill=120, width=max(6, w // 60))
    golge = golge.filter(ImageFilter.GaussianBlur(w // 80))
    return Image.composite(Image.new("RGB", img.size, (120, 118, 112)), out, golge)


def zor_boz(img, tur):
    if tur == "parlama":
        return _parlama(img)
    if tur == "kursun":
        return _kursun(img)
    if tur == "perspektif":
        return _perspektif(img)
    if tur == "kirisik":
        return _kirisik(img)
    img = _perspektif(_kursun(img))
    img = ImageEnhance.Brightness(img).enhance(0.8)
    return _parlama(img)


def boz(veri: bytes, tur: str | None) -> bytes:
    if not tur:
        return veri
    img = Image.open(io.BytesIO(veri)).convert("RGB")
    if tur == "bulanik":
        img = img.filter(ImageFilter.GaussianBlur(2.2))
    elif tur == "dusuk":
        w, h = img.size
        img = img.resize((w // 3, h // 3)).resize((w, h))
    elif tur == "egik":
        img = img.rotate(7, expand=True, fillcolor=(235, 233, 228))
    elif tur == "cok_egik":
        img = img.rotate(-20, expand=True, fillcolor=(235, 233, 228))
    elif tur == "asiri_egik":
        img = img.rotate(-35, expand=True, fillcolor=(235, 233, 228))
    elif tur == "golge":
        img = ImageEnhance.Brightness(ImageEnhance.Contrast(img).enhance(0.55)).enhance(0.6)
    elif tur in ("parlama", "kursun", "perspektif", "kirisik", "agir"):
        img = zor_boz(img, tur)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=60 if tur == "dusuk" else 88)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("klasor", nargs="?", default=str(KOK / "eval" / "sentetik"))
    ap.add_argument("--bozulma", default=None)
    a = ap.parse_args()
    klasor = Path(a.klasor)
    etiketler = json.loads((klasor / "etiketler.json").read_text())
    kayitlar = []
    for e in etiketler:
        veri = boz((klasor / e["dosya"]).read_bytes(), a.bozulma)
        t0 = time.time()
        try:
            r = reader.oku(veri)
        except reader.OkumaHatasi as exc:
            kayitlar.append({"dosya": e["dosya"], "hata": str(exc)})
            continue
        sure = time.time() - t0
        okunan = [s["metin"] for s in r["satirlar"]]
        soru = r["soru"]
        guvenler = [None] + [s.get("guven") for s in r["satirlar"]]
        gercek = [e["soru"]] + e["satirlar"]
        oku_tum = [soru] + okunan
        dogru_satir = [ayni_satir(x, y, e["mod"]) for x, y in zip(oku_tum, gercek)]
        dogru_satir += [False] * (len(gercek) - len(oku_tum))
        try:
            an = analiz(soru, r.get("mod") or e["mod"], okunan)
            ih = an["ilk_hata"]
            bulunan = ih["satir_no"] if ih else None
            kural = ih["kurallar"][0]["id"] if ih and ih["kurallar"] else None
        except Exception as exc:
            bulunan, kural = "ayristirilamadi", None
            an = {"hata": str(exc)}
        kayitlar.append({
            "dosya": e["dosya"], "font": e.get("font"), "sure_sn": round(sure, 1),
            **{a: e[a] for a in ("el_yazisi", "kagit", "isik", "cihaz", "sinif") if a in e},
            "okunan": oku_tum, "gercek": gercek, "satir_dogru": dogru_satir,
            "guvenler": guvenler,
            "mod_dogru": (r.get("mod") or e["mod"]) == e["mod"],
            "ilk_hata_beklenen": e["ilk_hata"], "ilk_hata_bulunan": bulunan,
            "ilk_hata_dogru": bulunan == e["ilk_hata"],
            "kural_beklenen": e["kural"], "kural_bulunan": kural,
            "kural_dogru": kural == e["kural"],
        })
        print(f'{e["dosya"]}: satır {sum(dogru_satir)}/{len(gercek)}  ilk hata {bulunan} '
              f'(beklenen {e["ilk_hata"]})  kural {kural}  {sure:.1f}s', flush=True)

    ok = [k for k in kayitlar if "hata" not in k]
    satirlar = [d for k in ok for d in k["satir_dogru"]]
    dogru_g = [g for k in ok for d, g in zip(k["satir_dogru"], k["guvenler"]) if d and g is not None]
    yanlis_g = [g for k in ok for d, g in zip(k["satir_dogru"], k["guvenler"]) if not d and g is not None]
    ozet = {
        "bozulma": a.bozulma or "yok", "kagit": len(etiketler), "okunan_kagit": len(ok),
        "satir_dogrulugu": round(sum(satirlar) / max(1, len(satirlar)), 3),
        "kagit_tam_dogru": sum(all(k["satir_dogru"]) for k in ok),
        "uctan_uca_ilk_hata": sum(k["ilk_hata_dogru"] for k in ok),
        "uctan_uca_kural": sum(k["kural_dogru"] for k in ok),
        "guven_dogru_ort": round(statistics.mean(dogru_g), 3) if dogru_g else None,
        "guven_yanlis_ort": round(statistics.mean(yanlis_g), 3) if yanlis_g else None,
        "sure_medyan_sn": round(statistics.median(k["sure_sn"] for k in ok), 1) if ok else None,
    }
    print(json.dumps(ozet, ensure_ascii=False, indent=1))
    out = KOK / "eval" / "sonuclar"
    out.mkdir(exist_ok=True)
    (out / f"okuma_{klasor.name}_{a.bozulma or 'yok'}.json").write_text(
        json.dumps({"ozet": ozet, "kayitlar": kayitlar}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
