from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .curriculum import KAZANIMLAR
from .tani import KARELER, SABLONLAR, _r, soru_kur

BANKA = Path(__file__).resolve().parents[2] / "data" / "alistirma_bankasi.json"

_TANI_ETIKET = [
    ("Parantez ve tam kare", "MAT.9.1.4"), ("Parantez ve tam kare", "MAT.9.1.4"),
    ("Köklü ifadeler", "MAT.8.1.2"), ("Üslü ifadeler", "MAT.8.1.1"), ("Üslü ifadeler", "MAT.8.1.1"),
    ("Üslü ifadeler", "MAT.8.1.1"), ("Üslü ifadeler", "MAT.8.1.1"), ("Üslü ifadeler", "MAT.8.1.1"),
    ("Üslü ifadeler", "MAT.8.1.1"), ("Parantez ve tam kare", "MAT.7.2.1"), ("Parantez ve tam kare", "MAT.7.2.1"),
    ("Kesirler", "MAT.7.1.4"), ("Kesirler", "MAT.7.1.4"), ("Rasyonel ifadeler", "MAT.9.1.4"),
    ("Karışık sadeleştirme", "MAT.9.1.4"), ("Parantez ve tam kare", "MAT.9.1.4"), ("Karışık sadeleştirme", "MAT.9.1.4"),
    ("Üslü ifadeler", "MAT.8.1.1"), ("Üslü ifadeler", "MAT.8.1.1"), ("Karışık sadeleştirme", "MAT.9.1.4"),
    ("Karışık sadeleştirme", "MAT.9.1.4"), ("Üslü ifadeler", "MAT.8.1.1"), ("Üslü ifadeler", "MAT.8.1.1"),
    ("Parantez ve tam kare", "MAT.9.1.4"),
    ("Birinci derece denklem", "MAT.7.2.2"), ("Birinci derece denklem", "MAT.7.2.2"), ("Birinci derece denklem", "MAT.7.2.2"),
    ("Eşitsizlik", "MAT.9.2.3"), ("İkinci derece denklem", "MAT.9.2.3"), ("Mutlak değer", "MAT.9.2.3"),
    ("Eşitsizlik", "MAT.9.2.3"), ("Birinci derece denklem", "MAT.7.2.2"), ("Eşitsizlik", "MAT.9.2.3"),
    ("İkinci derece denklem", "MAT.9.2.3"), ("Birinci derece denklem", "MAT.9.2.3"), ("Birinci derece denklem", "MAT.7.2.2"),
    ("Kesirler", "MAT.6.1.7"), ("Kesirler", "MAT.6.1.7"), ("Yüzde ve ondalık", "MAT.6.1.7"),
    ("Yüzde ve ondalık", "MAT.6.1.7"), ("Tam sayılar ve işlem sırası", "MAT.7.1.4"),
    ("Tam sayılar ve işlem sırası", "MAT.7.1.4"), ("Cebirsel ifadeler", "MAT.7.2.1"), ("Üslü ifadeler", "MAT.8.1.1"),
    ("Oran ve orantı", "MAT.7.1.6"), ("Köklü ifadeler", "MAT.9.1.1"), ("Logaritma", "MAT.11.3.5"),
    ("Logaritma", "MAT.11.3.5"), ("Trigonometri", "MAT.10.1.1"), ("Trigonometri", "MAT.11.3.2"),
]
assert len(_TANI_ETIKET) == len(SABLONLAR)


def _kokler(g, ayri=True):
    a = _r(g, 1, 6)
    b = _r(g, 1, 7, (a,) if ayri else ())
    return a, b


def _ikinci_carpan(g):
    a, b = _kokler(g)
    s1, s2 = g.choice([1, -1]), g.choice([1, -1])
    p, q = s1 * a, s2 * b
    bt, ct = -(p + q), p * q
    return f"x^2 {'+' if bt >= 0 else '-'} {abs(bt)}x {'+' if ct >= 0 else '-'} {abs(ct)} = 0".replace(" + 0x", "").replace(" - 0x", "")


EK_SABLONLAR = [
    ("coz", _ikinci_carpan, "İkinci derece denklem", "MAT.9.2.3"),
    ("coz", lambda g: f"x^2 - {_r(g, 2, 9)}x = 0", "İkinci derece denklem", "MAT.9.2.3"),
    ("coz", lambda g: f"{_r(g, 2, 4)}x^2 = {g.choice([8, 18, 32, 50, 72])}", "İkinci derece denklem", "MAT.9.2.3"),
    ("coz", lambda g: f"(x - {_r(g, 1, 5)})^2 = {g.choice([4, 9, 16, 25])}", "İkinci derece denklem", "MAT.9.2.3"),
    ("coz", lambda g: f"x^2 > {g.choice([4, 9, 16, 25, 36])}", "Eşitsizlik", "MAT.9.2.3"),
    ("coz", lambda g: f"{_r(g, 3, 7)}x - {_r(g, 1, 9)} = {_r(g, 1, 2)}x + {_r(g, 2, 12)}", "Birinci derece denklem", "MAT.7.2.2"),
    ("coz", lambda g: f"{_r(g, 2, 5)}(x - {_r(g, 1, 4)}) - {_r(g, 2, 3)}(x + {_r(g, 1, 4)}) = {_r(g, 1, 12)}", "Birinci derece denklem", "MAT.7.2.2"),
    ("coz", lambda g: f"x/{_r(g, 2, 3)} + x/{_r(g, 4, 6)} = {_r(g, 5, 10)}", "Birinci derece denklem", "MAT.7.2.2"),
    ("coz", lambda g: f"{_r(g, 2, 4)}(x + {_r(g, 1, 5)}) > {_r(g, 5, 9)}x - {_r(g, 1, 9)}", "Eşitsizlik", "MAT.9.2.3"),
    ("coz", lambda g: f"abs(x + {_r(g, 1, 5)}) < {_r(g, 2, 8)}", "Mutlak değer", "MAT.9.2.3"),
    ("coz", lambda g: f"abs({_r(g, 2, 3)}x - {_r(g, 1, 5)}) = {_r(g, 3, 9)}", "Mutlak değer", "MAT.9.2.3"),
    ("coz", lambda g: f"abs(x - {_r(g, 1, 5)}) >= {_r(g, 2, 6)}", "Mutlak değer", "MAT.9.2.3"),
    ("coz", lambda g: (lambda k: f"sqrt(x + {k * k - _r(g, 1, 3)}) = {k}")(_r(g, 2, 6)), "Köklü ifadeler", "MAT.8.1.2"),
    ("coz", lambda g: f"{g.choice([2, 3])}^(x + {_r(g, 1, 3)}) = {g.choice([8, 9, 16, 27, 32, 81])}", "Üslü ifadeler", "MAT.8.1.1"),
    ("sadelestir", lambda g: f"(x + {_r(g, 1, 5)})(x - {_r(g, 1, 5)})", "Parantez ve tam kare", "MAT.9.1.4"),
    ("sadelestir", lambda g: f"(x - {_r(g, 2, 6)})^2", "Parantez ve tam kare", "MAT.9.1.4"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)}(x - {_r(g, 1, 6)}) - {_r(g, 2, 4)}(x + {_r(g, 1, 6)})", "Parantez ve tam kare", "MAT.7.2.1"),
    ("sadelestir", lambda g: (lambda a: f"(x^2 - {a * a})/(x + {a})")(_r(g, 2, 6)), "Rasyonel ifadeler", "MAT.9.1.4"),
    ("sadelestir", lambda g: (lambda a: f"(x^2 + {a}x)/x")(_r(g, 2, 7)), "Rasyonel ifadeler", "MAT.9.1.4"),
    ("sadelestir", lambda g: f"{_r(g, 2, 9)} + {_r(g, 2, 5)}*{_r(g, 2, 5)} - ({_r(g, 6, 9)} - {_r(g, 1, 5)})", "Tam sayılar ve işlem sırası", "MAT.7.1.4"),
    ("sadelestir", lambda g: f"-{_r(g, 2, 9)} - (-{_r(g, 2, 9)}) + {_r(g, 2, 4)} * {_r(g, 2, 4)}", "Tam sayılar ve işlem sırası", "MAT.7.1.4"),
    ("sadelestir", lambda g: f"({_r(g, 2, 5)} - {_r(g, 6, 9)})^2 - {_r(g, 2, 4)}^2", "Tam sayılar ve işlem sırası", "MAT.7.1.4"),
    ("sadelestir", lambda g: f"{_r(g, 2, 4)} * ({_r(g, 1, 4)}/{_r(g, 5, 9)} + {_r(g, 1, 3)}/{_r(g, 5, 9)})", "Kesirler", "MAT.6.1.7"),
    ("sadelestir", lambda g: f"{_r(g, 1, 4)}/{_r(g, 5, 7)} / {_r(g, 2, 3)}", "Kesirler", "MAT.6.1.7"),
    ("sadelestir", lambda g: f"{g.choice([150, 200, 240, 300])} * %{g.choice([15, 30, 35, 45])}", "Yüzde ve ondalık", "MAT.6.1.7"),
    ("sadelestir", lambda g: f"1,{_r(g, 2, 5)} * 0,{_r(g, 2, 4)}", "Yüzde ve ondalık", "MAT.6.1.7"),
    ("coz", lambda g: f"{_r(g, 2, 4)}/x = {_r(g, 5, 9)}/{_r(g, 10, 18)}", "Oran ve orantı", "MAT.7.1.6"),
    ("coz", lambda g: f"(x + {_r(g, 1, 4)})/{_r(g, 2, 5)} = {_r(g, 2, 6)}/{_r(g, 3, 7)}", "Oran ve orantı", "MAT.7.1.6"),
    ("sadelestir", lambda g: f"{_r(g, 2, 5)}x - {_r(g, 2, 7)} + {_r(g, 2, 6)}", "Cebirsel ifadeler", "MAT.7.2.1"),
    ("sadelestir", lambda g: (lambda b: f"log_{b}({b ** _r(g, 1, 2)}x^2)")(g.choice([2, 3, 10])), "Logaritma", "MAT.11.3.5"),
    ("sadelestir", lambda g: (lambda b: f"log_{b}(x + {b ** _r(g, 1, 3)}) + log_{b}({b})")(g.choice([2, 3])), "Logaritma", "MAT.11.3.5"),
    ("sadelestir", lambda g: f"{g.choice(['sin', 'cos'])}(x + {g.choice([30, 60, 90, 180])}°)", "Trigonometri", "MAT.10.1.1"),
    ("coz", lambda g: f"sin(x) = {g.choice(['1/2', 'sqrt(2)/2', 'sqrt(3)/2'])}, 0° <= x < 360°", "Trigonometri", "MAT.11.3.2"),
    ("sadelestir", lambda g: f"{_r(g, 1, 3)}/{_r(g, 2, 4)} + {_r(g, 1, 4)}/{_r(g, 5, 6)}", "Kesirler", "MAT.7.1.4"),
    ("sadelestir", lambda g: f"{_r(g, 2, 3)}^{_r(g, 2, 3)} * {_r(g, 2, 3)}^(-1)", "Üslü ifadeler", "MAT.8.1.1"),
]


def _sablonlar():
    out = [(m, u, t, k) for (m, u), (t, k) in zip(SABLONLAR, _TANI_ETIKET)]
    return out + EK_SABLONLAR


def banka_uret(adet: int = 8, tohum: int = 11) -> List[Dict]:
    g = random.Random(tohum)
    banka, gorulen = [], set()
    for si, (mod, uret, tur, konu) in enumerate(_sablonlar()):
        n = 0
        for _ in range(adet * 5):
            metin = uret(g)
            if metin in gorulen:
                continue
            gorulen.add(metin)
            try:
                s = soru_kur(mod, metin)
            except Exception:
                s = None
            if not s:
                continue
            s.update({"id": f"A{len(banka):03d}", "sablon": si, "tur": tur, "konu": konu})
            banka.append(s)
            n += 1
            if n >= adet:
                break
    return banka


_ONBELLEK: Optional[List[Dict]] = None


def banka() -> List[Dict]:
    global _ONBELLEK
    if _ONBELLEK is None:
        if not BANKA.exists():
            BANKA.parent.mkdir(parents=True, exist_ok=True)
            BANKA.write_text(json.dumps(banka_uret(), ensure_ascii=False))
        _ONBELLEK = json.loads(BANKA.read_text())
    return _ONBELLEK


def konular() -> List[Dict]:
    sayac: Dict[str, Dict] = {}
    for s in banka():
        d = sayac.setdefault(s["tur"], {"tur": s["tur"], "soru": 0, "sablon": set()})
        d["soru"] += 1
        d["sablon"].add(s["sablon"])
    return [{"tur": d["tur"], "soru": d["soru"], "sablon": len(d["sablon"])} for d in sayac.values()]


def sec(tur: str = "", kural: str = "", kurallar: Sequence[str] = (), son: Sequence[str] = (),
        g: Optional[random.Random] = None) -> Optional[Dict]:
    g = g or random.Random()
    aday = banka()
    if tur:
        aday = [s for s in aday if s["tur"] == tur]
    hedef = [kural] if kural else list(kurallar)
    if hedef:
        aday = [s for s in aday if set(hedef) & set(s["tetik"])]
    if not aday:
        return None
    bk = {s["id"]: s for s in banka()}
    son_s = [bk[i] for i in son if i in bk]
    yakin_sablon = {s["sablon"] for s in son_s[-4:]}
    son_tur = son_s[-1]["tur"] if son_s else None
    gorulen = set(son)
    for filtre in (lambda s: s["sablon"] not in yakin_sablon and s["tur"] != son_tur and s["id"] not in gorulen,
                   lambda s: s["sablon"] not in yakin_sablon and s["id"] not in gorulen,
                   lambda s: s["id"] not in gorulen,
                   lambda s: True):
        kalan = [s for s in aday if filtre(s)]
        if kalan:
            break
    sablonlar = sorted({s["sablon"] for s in kalan})
    sb = g.choice(sablonlar)
    s = g.choice([s for s in kalan if s["sablon"] == sb])
    return dict(s, konu_baslik=KAZANIMLAR[s["konu"]]["baslik"])
