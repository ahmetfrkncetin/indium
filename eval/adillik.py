from __future__ import annotations

import argparse
import glob
import json
import math
import random
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(m - h, 3), round(m + h, 3))


def yukle(dosyalar):
    kayitlar = []
    for d in dosyalar:
        r = json.loads(Path(d).read_text())
        boz = r.get("ozet", {}).get("bozulma", "yok")
        for k in r["kayitlar"]:
            k = dict(k)
            k.setdefault("bozulma", boz)
            kayitlar.append(k)
    return kayitlar


def grup_ozeti(kayitlar, alan):
    gruplar = {}
    for k in kayitlar:
        gruplar.setdefault(str(k.get(alan, "?")), []).append(k)
    out = {}
    for g, ks in sorted(gruplar.items()):
        satir = [s for k in ks for s in k.get("satir_dogru", [])]
        ilk = [k["ilk_hata_dogru"] for k in ks if "ilk_hata_dogru" in k]
        out[g] = {"kagit": len(ks), "satir": len(satir),
                  "satir_dogrulugu": round(sum(satir) / len(satir), 3) if satir else None,
                  "satir_ga95": wilson(sum(satir), len(satir)),
                  "ilk_hata_dogrulugu": round(sum(ilk) / len(ilk), 3) if ilk else None}
    return gruplar, out


def fark_bootstrap(gruplar, tekrar=2000, tohum=0):
    g = random.Random(tohum)

    def oran(ks):
        s = [x for k in ks for x in k.get("satir_dogru", [])]
        return sum(s) / len(s) if s else float("nan")

    adlar = list(gruplar)
    gozlenen = {a: oran(gruplar[a]) for a in adlar}
    en_iyi, en_kotu = max(gozlenen, key=gozlenen.get), min(gozlenen, key=gozlenen.get)
    deltalar = []
    for _ in range(tekrar):
        o1 = oran([g.choice(gruplar[en_iyi]) for _ in gruplar[en_iyi]])
        o2 = oran([g.choice(gruplar[en_kotu]) for _ in gruplar[en_kotu]])
        deltalar.append(o1 - o2)
    deltalar.sort()
    alt, ust = deltalar[int(0.025 * tekrar)], deltalar[int(0.975 * tekrar) - 1]
    return {"en_iyi": en_iyi, "en_kotu": en_kotu, "delta": round(gozlenen[en_iyi] - gozlenen[en_kotu], 3),
            "delta_ga95": (round(alt, 3), round(ust, 3)),
            "yorum": "fark kanıtlanmadı (aralık 0'ı içeriyor)" if alt <= 0 <= ust else "anlamlı fark var"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dosyalar", nargs="*")
    ap.add_argument("--alan", action="append")
    args = ap.parse_args()
    dosyalar = args.dosyalar or sorted(glob.glob(str(KOK / "eval" / "sonuclar" / "okuma_sentetik_*.json")))
    alanlar = args.alan or ["font", "bozulma"]
    kayitlar = yukle(dosyalar)
    rapor = {"dosyalar": [Path(d).name for d in dosyalar], "kagit": len(kayitlar), "alanlar": {}}
    for alan in alanlar:
        gruplar, ozet = grup_ozeti(kayitlar, alan)
        f = fark_bootstrap(gruplar) if len(gruplar) > 1 else None
        rapor["alanlar"][alan] = {"gruplar": ozet, "fark": f}
        print(f"\n== {alan}")
        for gname, o in ozet.items():
            print(f"  {gname:28s} kâğıt={o['kagit']:3d} satır={o['satir']:4d} doğruluk={o['satir_dogrulugu']} "
                  f"GA95={o['satir_ga95']} ilk_hata={o['ilk_hata_dogrulugu']}")
        if f:
            print(f"  Δ ({f['en_iyi']} − {f['en_kotu']}) = {f['delta']}  GA95={f['delta_ga95']}  → {f['yorum']}")
    ad = "_".join(alanlar)
    (KOK / "eval" / "sonuclar" / f"adillik_{ad}.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
