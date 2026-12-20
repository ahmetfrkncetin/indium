from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "backend"))

from adim import sinif
from adim.malrules import KURAL


def auc(puanlar, etiketler):
    poz = [p for p, e in zip(puanlar, etiketler) if e]
    neg = [p for p, e in zip(puanlar, etiketler) if not e]
    if not poz or not neg:
        return None
    s = 0.0
    for a in poz:
        for b in neg:
            s += 1.0 if a > b else 0.5 if a == b else 0.0
    return s / (len(poz) * len(neg))


def main():
    rapor = {"siniflar": []}
    tum_p, tum_t, tum_e = [], [], []
    oranlar = []
    for soru_basina in (3, 6, 10):
        for tohum in range(10):
            kod = f"BENZETIM_{soru_basina}_{tohum}"
            veri = sinif.ornek_sinif(kod, ogrenci=24, soru_basina=soru_basina, tohum=100 + tohum)
            pano = sinif.pano(kod)
            ps, ts, es = [], [], []
            for o in pano["ogrenciler"]:
                gercek = set(veri["gercek_eksik"][o["ogrenci"]])
                for t, v in o["eksik"].items():
                    ps.append(v)
                    ts.append(t in gercek)
                    es.append(sum(1 for y in o["yanilgilar"]
                                  if KURAL[y].kazanim == t or t in KURAL[y].onkosul))
            tum_p += [(soru_basina, x) for x in ps]
            tum_t += [(soru_basina, x) for x in ts]
            tum_e += [(soru_basina, x) for x in es]
            oranlar.append(pano["oneri"]["oran"])
            sinif._yol(kod).unlink()
    for sb in (3, 6, 10):
        p = [v for s, v in tum_p if s == sb]
        t = [v for s, v in tum_t if s == sb]
        e = [v for s, v in tum_e if s == sb]
        r = {"ogrenci_basina_soru": sb, "nokta": len(p),
             "auc_panel": round(auc(p, t), 3), "auc_hata_sayimi": round(auc(e, t), 3)}
        rapor["siniflar"].append(r)
        print(r)
    rapor["acgozlu_optimum_orani_min"] = min(oranlar)
    rapor["acgozlu_optimum_orani_ort"] = round(sum(oranlar) / len(oranlar), 4)
    print("açgözlü / optimum: en düşük", min(oranlar), "ortalama", rapor["acgozlu_optimum_orani_ort"])
    (KOK / "eval" / "sonuclar" / "sinif_benzetimi.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
