from __future__ import annotations

import itertools
import json
import random
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .curriculum import KAZANIMLAR, ON_EKSIK, Q_DOGRUDAN, Q_ONKOSUL, SIZINTI, _parents, root_causes
from .malrules import KURAL, KUTUPHANE

KLASOR = Path(__file__).resolve().parents[2] / "data" / "siniflar"
KOD_RE = re.compile(r"^[A-Za-z0-9_-]{2,24}$")


def _yol(kod: str) -> Path:
    if not KOD_RE.match(kod):
        raise ValueError("Sınıf kodu 2–24 karakter olmalı; harf, rakam, - ve _ kullanılabilir.")
    return KLASOR / f"{kod}.json"


def oku(kod: str) -> Dict:
    p = _yol(kod)
    if p.exists():
        return json.loads(p.read_text())
    return {"kod": kod, "kayitlar": []}


def yaz(veri: Dict) -> None:
    KLASOR.mkdir(parents=True, exist_ok=True)
    _yol(veri["kod"]).write_text(json.dumps(veri, ensure_ascii=False, indent=1))


def _firsatlar(soru: str, mod: str) -> List[str]:
    if not soru or not soru.strip():
        return []
    try:
        from .tani import soru_kur
        s = soru_kur(mod, soru)
    except Exception:
        return []
    return s["tetik"] if s else []


def kaydet(kod: str, ogrenci: str, soru: str, mod: str, satirlar: Sequence[str], analiz: Dict) -> Dict:
    ogrenci = (ogrenci or "").strip()[:40] or "İsimsiz"
    ilk = analiz.get("ilk_hata")
    kural = ilk["kurallar"][0]["id"] if ilk and ilk.get("kurallar") else None
    ek = []
    if ilk and ilk.get("bilesik"):
        ek += [k for k in ilk["bilesik"] if k != kural]
    for h in analiz.get("ikincil") or []:
        ek += h.get("kurallar", [])[:1]
    kayit = {
        "zaman": int(time.time()), "ogrenci": ogrenci, "soru": soru, "mod": mod,
        "satirlar": list(satirlar), "dogru": ilk is None and analiz.get("adim_sayisi", 0) > 0,
        "hata_satiri": ilk["satir_no"] if ilk else None, "kural": kural, "ek": ek,
        "bilesik": bool(ilk and ilk.get("bilesik")), "ikincil": [h["satir_no"] for h in analiz.get("ikincil") or []],
        "firsat": _firsatlar(soru, mod) if ilk is None else [],
    }
    veri = oku(kod)
    veri["kayitlar"].append(kayit)
    yaz(veri)
    return kayit


def kapsama(p: Dict[str, Dict[str, float]], S: Sequence[str]) -> float:
    toplam = 0.0
    for ps in p.values():
        kal = 1.0
        for t in S:
            kal *= 1 - ps.get(t, 0.0)
        toplam += 1 - kal
    return toplam


def konu_sec(p: Dict[str, Dict[str, float]], k: int = 2) -> Dict:
    adaylar = sorted({t for ps in p.values() for t in ps})
    S: List[str] = []
    adimlar = []
    for _ in range(min(k, len(adaylar))):
        en, kazanc = None, -1.0
        for t in adaylar:
            if t in S:
                continue
            g = kapsama(p, S + [t]) - kapsama(p, S)
            if g > kazanc:
                en, kazanc = t, g
        S.append(en)
        adimlar.append({"kazanim": en, "marjinal": round(kazanc, 2)})
    deger = kapsama(p, S)
    opt_S, opt = S, deger
    for comb in itertools.combinations(adaylar, len(S)):
        v = kapsama(p, comb)
        if v > opt + 1e-9:
            opt_S, opt = list(comb), v
    return {"secilen": adimlar, "beklenen_ogrenci": round(deger, 2),
            "optimum": {"kazanimlar": list(opt_S), "beklenen_ogrenci": round(opt, 2)},
            "oran": round(deger / opt, 3) if opt else 1.0}


def pano(kod: str, k: int = 2) -> Dict:
    veri = oku(kod)
    ogr: Dict[str, Dict] = {}
    for r in veri["kayitlar"]:
        o = ogr.setdefault(r["ogrenci"], {"cozum": 0, "dogru": 0, "gozlenen": [], "gozlenmeyen": []})
        o["cozum"] += 1
        if r["dogru"]:
            o["dogru"] += 1
            o["gozlenmeyen"] += [f for f in r.get("firsat", []) if f in KURAL]
        elif r.get("kural"):
            o["gozlenen"].append(r["kural"])
        o["gozlenen"] += [k for k in r.get("ek", []) if k in KURAL]

    p: Dict[str, Dict[str, float]] = {}
    satirlar = []
    for ad, o in sorted(ogr.items()):
        kok = root_causes(o["gozlenen"], o["gozlenmeyen"])
        p[ad] = {kn.kazanim: kn.olasilik for kn in kok}
        satirlar.append({"ogrenci": ad, "cozum": o["cozum"], "dogru": o["dogru"],
                         "yanilgilar": o["gozlenen"],
                         "eksik": {t: round(v, 3) for t, v in p[ad].items()}})

    siklik: Dict[str, int] = {}
    kimde: Dict[str, set] = {}
    for ad, o in ogr.items():
        for g in o["gozlenen"]:
            siklik[g] = siklik.get(g, 0) + 1
            kimde.setdefault(g, set()).add(ad)
    yanilgilar = [{"id": g, "ad": KURAL[g].ad, "kazanim": KURAL[g].kazanim, "sayi": n,
                   "ogrenci_sayisi": len(kimde[g])}
                  for g, n in sorted(siklik.items(), key=lambda t: -t[1])]

    kazanimlar = sorted({t for ps in p.values() for t in ps},
                        key=lambda t: (KAZANIMLAR[t]["sinif"], t))
    secim = konu_sec(p, k) if p else None
    if secim:
        for a in secim["secilen"]:
            t = a["kazanim"]
            a["baslik"] = KAZANIMLAR[t]["baslik"]
            a["sinif"] = KAZANIMLAR[t]["sinif"]
            a["ogrenciler"] = sorted([s for s, ps in p.items() if ps.get(t, 0) >= 0.5],
                                     key=lambda s: -p[s][t])
            ornek = [y for y in yanilgilar if y["kazanim"] == t or t in KURAL[y["id"]].onkosul]
            a["ornek_yanilgi"] = ornek[0]["ad"] if ornek else None
    return {
        "kod": kod, "ogrenci_sayisi": len(ogr), "cozum_sayisi": len(veri["kayitlar"]),
        "kazanimlar": [{"kod": t, "sinif": KAZANIMLAR[t]["sinif"], "baslik": KAZANIMLAR[t]["baslik"]}
                       for t in kazanimlar],
        "ogrenciler": satirlar, "yanilgilar": yanilgilar, "oneri": secim,
    }


def ornek_sinif(kod: str = "ORNEK", ogrenci: int = 24, soru_basina: int = 6, tohum: int = 3) -> Dict:
    from .tani import banka
    g = random.Random(tohum)
    sorular = banka()
    adlar = ["Ada", "Baran", "Cemre", "Deniz", "Ece", "Furkan", "Gül", "Hasan", "Irmak", "Jale",
             "Kerem", "Lale", "Mert", "Nisa", "Onur", "Pelin", "Rüzgar", "Selin", "Tuna", "Umut",
             "Vera", "Yağız", "Zeynep", "Arda", "Beril", "Can", "Duru", "Emir"]
    dugumler = sorted({c for r in KUTUPHANE for c in _parents(r.id)})
    veri = {"kod": kod, "kayitlar": [], "sentetik": True, "gercek_eksik": {}}
    for i in range(ogrenci):
        ad = adlar[i % len(adlar)] + ("" if i < len(adlar) else f" {i // len(adlar) + 1}")
        eksik = {c for c in dugumler if g.random() < ON_EKSIK}
        veri["gercek_eksik"][ad] = sorted(eksik)
        for s in g.sample(sorular, soru_basina):
            yapilan = None
            for kid in g.sample(s["tetik"], len(s["tetik"])):
                stay = 1 - SIZINTI
                for c, q in _parents(kid).items():
                    if c in eksik:
                        stay *= 1 - q
                if g.random() < 1 - stay:
                    yapilan = kid
                    break
            veri["kayitlar"].append({
                "zaman": 0, "ogrenci": ad, "soru": s["metin"], "mod": s["mod"], "satirlar": [],
                "dogru": yapilan is None, "hata_satiri": None if yapilan is None else 1,
                "kural": yapilan, "firsat": s["tetik"] if yapilan is None else [],
            })
    yaz(veri)
    return veri
