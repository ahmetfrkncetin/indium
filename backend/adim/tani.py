from __future__ import annotations

import json
import re
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import sympy as sp

from .malrules import KURAL, KUTUPHANE, rewrites
from .parse import ParseError, parse_expr_tr, parse_line
from .verify import _solution_set, compare_expr

BANKA = Path(__file__).resolve().parents[2] / "data" / "soru_bankasi.json"
DOGRU, DIKKATSIZ = "DOGRU", "DIKKATSIZ"
HIPOTEZLER = [DOGRU, DIKKATSIZ] + [r.id for r in KUTUPHANE]
EPS = 0.10
ESIK = 0.90
EN_FAZLA = 6
X = sp.Symbol("x", real=True)


def _r(rng, a, b, haric=()):
    while True:
        v = rng.randint(a, b)
        if v not in haric:
            return v


KARELER = [(9, 16), (36, 64), (16, 9), (25, 144), (64, 36)]

SABLONLAR = [
    ("sadelestir", lambda g: f"(x + {_r(g, 2, 7)})^2"),
    ("sadelestir", lambda g: f"({_r(g, 2, 4)}x + {_r(g, 1, 5)})^2"),
    ("sadelestir", lambda g: "sqrt({} + {})".format(*g.choice(KARELER))),
    ("sadelestir", lambda g: f"x^{_r(g, 2, 4)} * x^{_r(g, 2, 5)}"),
    ("sadelestir", lambda g: f"(x^{_r(g, 2, 4)})^{_r(g, 2, 3)}"),
    ("sadelestir", lambda g: f"({_r(g, 2, 5)}x)^{_r(g, 2, 3)}"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)}^(-{_r(g, 1, 2)})"),
    ("sadelestir", lambda g: f"{_r(g, 2, 4)}^{_r(g, 3, 4)}"),
    ("sadelestir", lambda g: f"{_r(g, 3, 9)}^0 + {_r(g, 1, 5)}"),
    ("sadelestir", lambda g: f"{_r(g, 6, 12)} - (x + {_r(g, 2, 5)})"),
    ("sadelestir", lambda g: f"{_r(g, 2, 6)}(x + {_r(g, 2, 7)})"),
    ("sadelestir", lambda g: f"{_r(g, 6, 12)}/({_r(g, 1, 3)} + {_r(g, 1, 3)})"),
    ("sadelestir", lambda g: f"1/{_r(g, 2, 3)} + 1/{_r(g, 4, 6)}"),
    ("sadelestir", lambda g: f"(x + {_r(g, 2, 9)})/x"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)}(x + {_r(g, 2, 6)}) - (x + {_r(g, 2, 6)})"),
    ("sadelestir", lambda g: f"(x + {_r(g, 2, 5)})^2 - x^2"),
    ("sadelestir", lambda g: f"{_r(g, 2, 4)}(x + {_r(g, 1, 5)}) + x^{_r(g, 2, 3)} * x^{_r(g, 2, 3)}"),
    ("sadelestir", lambda g: (lambda t: f"{t}^{_r(g, 2, 3)} * {t}^{_r(g, 2, 4)}")(_r(g, 2, 3))),
    ("sadelestir", lambda g: f"{_r(g, 3, 9)}^0 + (x^{_r(g, 2, 3)})^{_r(g, 2, 4)}"),
    ("sadelestir", lambda g: f"({_r(g, 2, 4)}x)^2 + x^{_r(g, 2, 3)} * x^{_r(g, 4, 5)}"),
    ("sadelestir", lambda g: f"{_r(g, 8, 12)} - (x + {_r(g, 2, 5)}) + {_r(g, 3, 9)}^0"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)}^(-1) + {_r(g, 3, 9)}^0"),
    ("sadelestir", lambda g: f"({_r(g, 2, 3)}x)^3 - (x^2)^{_r(g, 2, 3)}"),
    ("sadelestir", lambda g: f"(x + {_r(g, 2, 4)})^2 - {_r(g, 2, 4)}(x + {_r(g, 1, 5)})"),
    ("coz", lambda g: f"{_r(g, 2, 6)}x + {_r(g, 2, 9)} = {_r(g, 20, 40)}"),
    ("coz", lambda g: f"{_r(g, 2, 5)}(x + {_r(g, 1, 6)}) = {_r(g, 20, 40)}"),
    ("coz", lambda g: f"{_r(g, 9, 15)} - (x + {_r(g, 1, 5)}) = {_r(g, 1, 4)}"),
    ("coz", lambda g: f"-{_r(g, 2, 5)}x + {_r(g, 1, 6)} < {_r(g, 10, 20)}"),
    ("coz", lambda g: f"x^2 = {g.choice([4, 9, 16, 25, 36, 49])}"),
    ("coz", lambda g: f"abs(x - {_r(g, 1, 6)}) = {_r(g, 2, 9)}"),
    ("coz", lambda g: f"{_r(g, 2, 5)}x + {_r(g, 1, 6)} <= {_r(g, 15, 30)}"),
    ("coz", lambda g: f"x/{_r(g, 2, 5)} + {_r(g, 1, 6)} = {_r(g, 7, 12)}"),
    ("coz", lambda g: f"x^2 < {g.choice([4, 9, 16, 25, 36])}"),
    ("coz", lambda g: f"x(x + {_r(g, 1, 6)}) = {_r(g, 7, 12)}x"),
    ("coz", lambda g: f"(x + {_r(g, 2, 5)})^2 = x^2 + {_r(g, 20, 40)}"),
    ("coz", lambda g: f"{_r(g, 2, 4)}(x + {_r(g, 1, 4)}) - (x + {_r(g, 1, 6)}) = {_r(g, 10, 25)}"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)} * {_r(g, 1, 4)}/{_r(g, 5, 9)}"),
    ("sadelestir", lambda g: f"({_r(g, 1, 4)}/{_r(g, 5, 7)}) / ({_r(g, 2, 3)}/{_r(g, 8, 9)})"),
    ("sadelestir", lambda g: f"%{g.choice([10, 20, 25, 40])} * {g.choice([40, 60, 80, 120])}"),
    ("sadelestir", lambda g: f"0,{_r(g, 2, 4)} * 0,{_r(g, 2, 3)}"),
    ("sadelestir", lambda g: f"{_r(g, 3, 9)} - (-{_r(g, 2, 6)})"),
    ("sadelestir", lambda g: f"{_r(g, 2, 6)} + {_r(g, 2, 5)} * {_r(g, 2, 5)}"),
    ("sadelestir", lambda g: f"{_r(g, 2, 7)} + {_r(g, 2, 5)}x + {_r(g, 2, 4)}x"),
    ("sadelestir", lambda g: f"-{_r(g, 2, 5)}^2 + {_r(g, 1, 9)}"),
    ("coz", lambda g: f"x/{_r(g, 2, 5)} = {_r(g, 2, 4)}/{g.choice([5, 7])}"),
    ("sadelestir", lambda g: f"sqrt((x - {_r(g, 1, 6)})^2)"),
    ("sadelestir", lambda g: (lambda b: f"log_{b}(x + {b ** _r(g, 2, 3)})")(g.choice([2, 3]))),
    ("sadelestir", lambda g: (lambda b: f"log_{b}({b ** _r(g, 2, 3)}x)")(g.choice([2, 3]))),
    ("sadelestir", lambda g: f"{g.choice(['sin', 'cos'])}(x + {g.choice([90, 180])}°)"),
    ("coz", lambda g: f"{g.choice(['sin', 'cos'])}(x) = {g.choice(['1/2', 'sqrt(3)/2', 'sqrt(2)/2'])}, 0° <= x < 360°"),
]


def _sayilastir(e):
    return sp.sympify(e.doit() if hasattr(e, "doit") else e).xreplace({sp.Symbol("x"): X})


def _cozum_yolu(R) -> List:
    yol = [R]
    try:
        f = sp.expand(_sayilastir(R.lhs) - _sayilastir(R.rhs))
        p = sp.Poly(f, X)
    except Exception:
        return yol
    if p.degree() != 1:
        return yol
    a, b = p.all_coeffs()
    c = _sayilastir(R.rhs)
    if not c.is_number:
        c = sp.Integer(0)
    b2 = b + c
    sol = sp.Add(sp.Mul(a, X, evaluate=False), b2, evaluate=False) if b2 != 0 else sp.Mul(a, X, evaluate=False)
    yol.append(R.func(sol, c, evaluate=False))
    yol.append(R.func(sp.Mul(a, X, evaluate=False), c - b2, evaluate=False))
    return yol


def _ifade_cevaplari(E, kural) -> List[sp.Expr]:
    out = []
    if kural.seviye != "ifade":
        return out
    for c in rewrites(E, kural.uygula, limit=40):
        try:
            v = sp.simplify(_sayilastir(c))
        except Exception:
            continue
        out.append(v)
    return out


def _baginti_cevaplari(R, kural) -> List[sp.Set]:
    if isinstance(R, sp.And):
        ana, kosul = R.args[0], R.args[1:]
        ic = [a for a in R.args if isinstance(a, sp.Equality)]
        if ic:
            ana = ic[0]
            kosul = [a for a in R.args if a is not ana]
        return [sp.Intersection(c, *[_solution_set(k, X) for k in kosul]) for c in _baginti_cevaplari(ana, kural)]
    for durum in _cozum_yolu(R):
        adaylar = []
        if kural.seviye == "baginti":
            adaylar = kural.uygula(durum)
        else:
            for taraf in (0, 1):
                kok = durum.lhs if taraf == 0 else durum.rhs
                for alt in rewrites(kok, kural.uygula, limit=40):
                    adaylar.append(durum.func(alt, durum.rhs, evaluate=False) if taraf == 0
                                   else durum.func(durum.lhs, alt, evaluate=False))
        out = []
        for c in adaylar:
            try:
                out.append(_solution_set(c, X))
            except Exception:
                continue
        if out:
            return out
    return []


def _ayni(mod, a, b) -> bool:
    if mod == "coz":
        return a == b
    try:
        return compare_expr(a, b).dogru
    except Exception:
        return False


def soru_kur(mod: str, metin: str) -> Optional[Dict]:
    if mod == "coz":
        R = parse_line(metin, "coz")[0].as_relation()
        dogru = _solution_set(R, X)
        hesap = lambda k: _baginti_cevaplari(R, k)
    else:
        E = parse_expr_tr(metin)
        dogru = sp.simplify(_sayilastir(E))
        hesap = lambda k: _ifade_cevaplari(E, k)

    siniflar: List = [dogru]

    def sinif(v) -> int:
        for i, s in enumerate(siniflar):
            if _ayni(mod, s, v):
                return i
        siniflar.append(v)
        return len(siniflar) - 1

    pay: Dict[str, Dict[int, float]] = {DOGRU: {0: 1.0}}
    tetik = []
    for k in KUTUPHANE:
        try:
            cevaplar = [v for v in hesap(k) if v is not None]
        except Exception:
            cevaplar = []
        if not cevaplar:
            pay[k.id] = {0: 1.0}
            continue
        d: Dict[int, float] = {}
        for v in cevaplar:
            i = sinif(v)
            d[i] = d.get(i, 0.0) + 1.0 / len(cevaplar)
        pay[k.id] = d
        if any(i != 0 for i in d):
            tetik.append(k.id)
    if not tetik:
        return None
    return {
        "mod": mod, "metin": metin, "tetik": tetik,
        "siniflar": [sp.srepr(s) for s in siniflar],
        "gosterim": [str(s) for s in siniflar],
        "pay": {h: {str(i): round(p, 4) for i, p in d.items()} for h, d in pay.items()},
    }


def banka_uret(adet: int = 8, tohum: int = 7) -> List[Dict]:
    g = random.Random(tohum)
    banka, gorulen = [], set()
    for mod, uret in SABLONLAR:
        n = 0
        for _ in range(adet * 4):
            metin = uret(g)
            if metin in gorulen:
                continue
            gorulen.add(metin)
            try:
                s = soru_kur(mod, metin)
            except (ParseError, Exception):
                s = None
            if s:
                s["id"] = f"S{len(banka):03d}"
                banka.append(s)
                n += 1
            if n >= adet:
                break
    return banka


_BANKA_ONBELLEK: Optional[List[Dict]] = None


def banka() -> List[Dict]:
    global _BANKA_ONBELLEK
    if _BANKA_ONBELLEK is None:
        if not BANKA.exists():
            BANKA.parent.mkdir(parents=True, exist_ok=True)
            BANKA.write_text(json.dumps(banka_uret(), ensure_ascii=False))
        _BANKA_ONBELLEK = json.loads(BANKA.read_text())
    return _BANKA_ONBELLEK


def olabilirlik(soru: Dict, h: str, sinif: int, eps: float = EPS) -> float:
    K = len(soru["siniflar"]) + 1
    if h == DIKKATSIZ:
        return 1.0 / K
    m = soru["pay"].get(h, {"0": 1.0}).get(str(sinif), 0.0)
    return (1 - eps) * m + eps / K


_CIFT_ONBELLEK: Dict[Tuple[str, str, str], Dict] = {}


def cift_adi(a: str, b: str) -> str:
    return "+".join(sorted((a, b)))


def _bilesik_cevaplar(soru: Dict, k1, k2) -> List:
    from .malrules import _adaylar
    out = []
    if soru["mod"] == "coz":
        R = parse_line(soru["metin"], "coz")[0].as_relation()
        for durum in _cozum_yolu(R):
            for a, b in ((k1, k2), (k2, k1)):
                for c1 in _adaylar(durum, a, True)[:20]:
                    for c2 in _adaylar(c1, b, True)[:20]:
                        try:
                            out.append(_solution_set(c2, X))
                        except Exception:
                            continue
            if out:
                return out
        return out
    E = parse_expr_tr(soru["metin"])
    for a, b in ((k1, k2), (k2, k1)):
        for c1 in _adaylar(E, a, False)[:20]:
            for c2 in _adaylar(c1, b, False)[:20]:
                try:
                    out.append(sp.simplify(_sayilastir(c2)))
                except Exception:
                    continue
    return out


def cift_sorusu(soru: Dict, a: str, b: str) -> Dict:
    ad = cift_adi(a, b)
    anahtar = (soru["id"], a, b)
    if anahtar in _CIFT_ONBELLEK:
        return _CIFT_ONBELLEK[anahtar]
    yeni = dict(soru, pay=dict(soru["pay"]), siniflar=list(soru["siniflar"]))
    ta, tb = a in soru["tetik"], b in soru["tetik"]
    if ta and tb:
        try:
            cevaplar = _bilesik_cevaplar(soru, KURAL[a], KURAL[b])
        except Exception:
            cevaplar = []
        d: Dict[str, float] = {}
        for v in cevaplar:
            i = next((j for j, sx in enumerate(yeni["siniflar"]) if _ayni(soru["mod"], sp.sympify(sx), v)), None)
            if i is None:
                yeni["siniflar"].append(sp.srepr(v))
                i = len(yeni["siniflar"]) - 1
            d[str(i)] = d.get(str(i), 0.0) + 1.0 / len(cevaplar)
        yeni["pay"][ad] = d or dict(soru["pay"][a])
    elif ta:
        yeni["pay"][ad] = dict(soru["pay"][a])
    elif tb:
        yeni["pay"][ad] = dict(soru["pay"][b])
    else:
        yeni["pay"][ad] = {"0": 1.0}
    _CIFT_ONBELLEK[anahtar] = yeni
    return yeni


def guncelle(p: Dict[str, float], soru: Dict, sinif: int, eps: float = EPS) -> Dict[str, float]:
    q = {h: p[h] * olabilirlik(soru, h, sinif, eps) for h in p}
    z = sum(q.values()) or 1.0
    return {h: v / z for h, v in q.items()}


def entropi(p: Dict[str, float]) -> float:
    return -sum(v * math.log2(v) for v in p.values() if v > 0)


def bilgi_kazanci(p: Dict[str, float], soru: Dict, eps: float = EPS) -> float:
    H0 = entropi(p)
    beklenen = 0.0
    for a in list(range(len(soru["siniflar"]))) + [-1]:
        pa = sum(p[h] * olabilirlik(soru, h, a, eps) for h in p)
        if pa > 0:
            beklenen += pa * entropi(guncelle(p, soru, a, eps))
    return H0 - beklenen


def oncul(gozlenen: Sequence[str] = (), cift: Optional[Sequence[str]] = None) -> Dict[str, float]:
    p = {DOGRU: 0.30, DIKKATSIZ: 0.15}
    for r in KUTUPHANE:
        p[r.id] = r.on_olasilik
    if cift:
        a, b = cift
        p[cift_adi(a, b)] = min(KURAL[a].on_olasilik, KURAL[b].on_olasilik) / 2
        gozlenen = list(gozlenen) + [cift_adi(a, b)]
    for g in gozlenen:
        for h in p:
            p[h] *= (1 - EPS) if h == g else (0.15 if h == DIKKATSIZ else EPS / 5)
    z = sum(p.values())
    return {h: v / z for h, v in p.items()}


def soru_sec(p: Dict[str, float], sorulan: Sequence[str] = (), politika: str = "bilgi",
             rng: Optional[random.Random] = None, havuz: Optional[List[Dict]] = None) -> Optional[Dict]:
    adaylar = [s for s in (havuz or banka()) if s["id"] not in sorulan]
    if not adaylar:
        return None
    if politika == "rastgele":
        return (rng or random).choice(adaylar)
    return max(adaylar, key=lambda s: bilgi_kazanci(p, s))


def _cevap_kumesi(metin: str):
    s = metin.replace("±", "+-").replace("veya", ",").replace("ya da", ",").strip().strip("{}")
    parcalar = [t for t in s.replace(";", ",").split(",") if t.strip()]
    kume = sp.S.EmptySet
    for t in parcalar:
        t = t.strip()
        if "+-" in t:
            sol, sag = (t.split("=", 1) if "=" in t else ("x", t))
            v = parse_expr_tr(sag.replace("+-", ""))
            kume = kume.union(sp.FiniteSet(v, -v))
            continue
        if not any(op in t for op in "=<>≤≥"):
            t = "x = " + t
        R = parse_line(t, "coz")[0].as_relation()
        kume = kume.union(_solution_set(R, X))
    return kume


def sinifla(soru: Dict, cevap: str) -> int:
    try:
        v = _cevap_kumesi(cevap) if soru["mod"] == "coz" else sp.simplify(_sayilastir(parse_expr_tr(cevap)))
    except Exception:
        return -1
    for i, s in enumerate(soru["siniflar"]):
        if _ayni(soru["mod"], sp.sympify(s), v):
            return i
    return -1


@dataclass
class Oturum:
    gozlenen: List[str] = field(default_factory=list)
    cevaplar: List[Tuple[str, str]] = field(default_factory=list)
    cift: Optional[List[str]] = None

    def durum(self) -> Dict:
        havuz = banka()
        if self.cift:
            a, b = self.cift
            havuz = [cift_sorusu(s, a, b) if (a in s["tetik"] or b in s["tetik"]) else
                     dict(s, pay=dict(s["pay"], **{cift_adi(a, b): {"0": 1.0}})) for s in havuz]
        bk = {s["id"]: s for s in havuz}
        p = oncul(self.gozlenen, self.cift)
        gecmis = []
        for sid, cevap in self.cevaplar:
            s = bk[sid]
            i = sinifla(s, cevap)
            p = guncelle(p, s, i)
            gecmis.append({"soru": sid, "cevap": cevap, "sinif": i,
                           "aciklayan": [h for h in p if h != DIKKATSIZ
                                         and s["pay"].get(h, {"0": 1}).get(str(i), 0) > 0]})
        en = max(p, key=p.get)
        bitti = p[en] >= ESIK or len(self.cevaplar) >= EN_FAZLA
        sonraki = None if bitti else soru_sec(p, [c[0] for c in self.cevaplar], havuz=havuz)
        if sonraki is None:
            bitti = True
        return {
            "sonsal": dict(sorted(((h, round(v, 4)) for h, v in p.items()), key=lambda t: -t[1])),
            "entropi": round(entropi(p), 3),
            "en_olasi": en, "bitti": bitti, "gecmis": gecmis,
            "soru": None if sonraki is None else {"id": sonraki["id"], "mod": sonraki["mod"],
                                                   "metin": sonraki["metin"],
                                                   "bilgi_kazanci": round(bilgi_kazanci(p, sonraki), 3)},
        }


def _yaz(v) -> str:
    from .parse import loglari_topla
    v = loglari_topla(v)
    t = str(v).replace("**", "^")
    t = re.sub(r"(\d+\.\d*?[1-9])0+\b|(\d+)\.0+\b", lambda m: m.group(1) or m.group(2), t)
    return re.sub(r"(\d)\.(\d)", r"\1,\2", t)


def cevap_metni(soru: Dict, i: int) -> str:
    v = sp.sympify(soru["siniflar"][i])
    if soru["mod"] != "coz":
        return _yaz(sp.expand(v) if i == 0 and not v.has(sp.log, sp.sin, sp.cos) else v)
    derece = "°" in soru["metin"]
    if isinstance(v, sp.FiniteSet):
        if not v:
            return "Çözüm yok"
        def ogeyi(e):
            return f"{sp.nsimplify(e * 180 / sp.pi)}°" if derece else _yaz(e)
        return ", ".join(f"x = {ogeyi(e)}" for e in sorted(v, key=lambda t: float(t)))
    if v is sp.S.EmptySet:
        return "Çözüm yok"
    if isinstance(v, sp.Interval):
        parca = []
        if v.start != -sp.oo:
            parca.append(f"x {'>' if v.left_open else '>='} {v.start}")
        if v.end != sp.oo:
            parca.append(f"x {'<' if v.right_open else '<='} {v.end}")
        if len(parca) == 2:
            a = f"{v.start} {'<' if v.left_open else '<='} x {'<' if v.right_open else '<='} {v.end}"
            return a
        return parca[0] if parca else "her x"
    return str(v)


def ikiz(kural: str, haric: str = "", tohum: Optional[int] = None) -> Optional[Dict]:
    adaylar = [s for s in banka() if kural in s["tetik"] and s["metin"].replace(" ", "") != haric.replace(" ", "")]
    if not adaylar:
        return None
    def paylasan(s):
        i = next(iter(s["pay"][kural]))
        return sum(1 for h, d in s["pay"].items() if i in d)
    adaylar.sort(key=paylasan)
    g = random.Random(tohum)
    return g.choice(adaylar[: max(3, len(adaylar) // 3)])


def ikiz_denetle(soru: Dict, cevap: str) -> Dict:
    i = sinifla(soru, cevap)
    aciklayan = [h for h in soru["pay"] if h not in (DOGRU,) and str(i) in soru["pay"][h] and i != 0]
    return {"sinif": i, "dogru": i == 0, "okunamadi": i == -1, "yanilgilar": aciklayan}


def secenekler(soru: Dict, oncelik: str = "") -> List[Dict]:
    sec = []
    for i in range(len(soru["siniflar"])):
        kurallar = [h for h, d in soru["pay"].items() if h != DOGRU and str(i) in d and i != 0]
        if i != 0 and not kurallar:
            continue
        sec.append({"sinif": i, "metin": cevap_metni(soru, i), "kurallar": kurallar})
    sec.sort(key=lambda o: (o["sinif"] != 0, oncelik not in o["kurallar"]))
    sec = sec[:5]
    random.Random(soru["id"]).shuffle(sec)
    return sec
