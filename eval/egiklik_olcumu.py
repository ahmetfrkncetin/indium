from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from PIL import Image

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))

from adim import reader
from adim.reader import egiklik_bul

ACILAR = (0, 7, -20, 30, -35, 40)


def main():
    dosyalar = [f for k in ("sentetik", "gercek", "gercek2") for f in sorted((KOK / "eval" / k).glob("*.jp*g"))]
    kayit, t0 = [], time.time()
    for f in dosyalar:
        img = Image.open(f).convert("RGB")
        for aci in ACILAR:
            r = img.rotate(aci, expand=True, fillcolor=(235, 233, 228)) if aci else img
            b = egiklik_bul(r)
            kayit.append({"dosya": f"{f.parent.name}/{f.name}", "dondurulen": aci, "bulunan": b,
                          "kalan": round(abs(aci + b), 2)})
    n = len(kayit)
    buyuk = [k for k in kayit if abs(k["dondurulen"]) >= reader.EGIKLIK_ALT + 5]
    ozet = {
        "durum": n, "kagit": len(dosyalar),
        "ortalama_egiklik_once": round(sum(abs(k["dondurulen"]) for k in kayit) / n, 2),
        "ortalama_kalan": round(sum(k["kalan"] for k in kayit) / n, 2),
        "kotulesen": sum(k["kalan"] > abs(k["dondurulen"]) + 0.5 for k in kayit),
        "buyuk_egiklik": len(buyuk), "buyuk_duzelen": sum(k["kalan"] <= 3 for k in buyuk),
        "esik_alti_dondurulen": sum(abs(k["dondurulen"]) < reader.EGIKLIK_ALT and k["bulunan"] != 0 for k in kayit),
        "esik": reader.EGIKLIK_ALT, "arama_siniri": reader.EGIKLIK_SINIR,
        "sure_sn": round(time.time() - t0, 1),
    }
    print(json.dumps(ozet, ensure_ascii=False))
    (KOK / "eval" / "sonuclar" / "egiklik.json").write_text(json.dumps({"ozet": ozet, "kayitlar": kayit},
                                                                        ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
