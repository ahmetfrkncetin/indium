from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import sympy as sp
from sympy.printing.str import StrPrinter

from .mathml import _obj
from .parse import ParseError, parse_line
from .verify import TRIG_ARALIK, _solution_set, compare_expr, compare_rel, tanim_kaybi

OP = {sp.Eq: "=", sp.Lt: "<", sp.Le: "≤", sp.Gt: ">", sp.Ge: "≥", sp.Ne: "≠"}
CEVIR = {sp.Lt: sp.Gt, sp.Le: sp.Ge, sp.Gt: sp.Lt, sp.Ge: sp.Le, sp.Eq: sp.Eq}
MML_OP = {"=": "=", "<": "&lt;", "≤": "≤", ">": "&gt;", "≥": "≥", "≠": "≠"}


class CozulemezHata(ValueError):
    pass


class Zincir:
    def __init__(self, *ogeler):
        self.o = ogeler


class _DuzYazici(StrPrinter):
    def _print_Mul(self, e):
        args = list(e.args)
        if args and args[0] == -1 and len(args) > 1:
            ic = args[1] if len(args) == 2 else sp.Mul(*args[1:], evaluate=False)
            t = self._print(ic)
            return "-" + (f"({t})" if isinstance(ic, sp.Add) or t.startswith("-") else t)
        pay = [a for a in args if not (isinstance(a, sp.Pow) and a.exp == -1)]
        payda = [a.base for a in args if isinstance(a, sp.Pow) and a.exp == -1]

        def parca(fs):
            out = []
            for f in fs:
                t = self._print(f)
                if isinstance(f, (sp.Add, sp.Mul)) or (f.is_Number and f.is_negative and out) or (
                        isinstance(f, sp.Rational) and not f.is_Integer):
                    t = f"({t})"
                out.append(t)
            return "*".join(out)
        if payda:
            ust = parca(pay) if pay else "1"
            alt = parca(payda)
            if len(payda) > 1 or isinstance(payda[0], (sp.Mul, sp.Add)):
                alt = f"({alt})" if not alt.startswith("(") or len(payda) > 1 else alt
            return f"{ust}/{alt}"
        return parca(args)


def _duz(o) -> str:
    if isinstance(o, str):
        return o
    if isinstance(o, Zincir):
        return " ".join(x if isinstance(x, str) else _duz(x) for x in o.o)
    if isinstance(o, sp.core.relational.Relational):
        return f"{_duz(o.lhs)} {OP[type(o)]} {_duz(o.rhs)}"
    s = _DuzYazici({"order": "none"}).doprint(o)
    s = s.replace("**", "^").replace("Abs(", "abs(").replace("exp(", "e^(")
    s = re.sub(r"\bpi\b", "π", s)
    s = re.sub(r"(\d+)\.(\d+)", lambda m: m.group(1) + ("," + m.group(2).rstrip("0") if m.group(2).rstrip("0") else ""), s)
    s = re.sub(r"e\^\((\w+)\)", r"e^\1", s)
    s = re.sub(r"(\d)\*(?=[a-z(])", r"\1", s)
    return s.replace("*", "·")


def _mml(o) -> str:
    if isinstance(o, str):
        return f'<mspace width="0.5em"/><mtext>{html.escape(o)}</mtext><mspace width="0.5em"/>'
    if isinstance(o, Zincir):
        return "".join(f"<mo>{MML_OP[x]}</mo>" if isinstance(x, str) else _obj(x) for x in o.o)
    return _obj(o)


class Yol:
    def __init__(self):
        self.adimlar: List[Dict] = []
        self.genel = False
        self.sistem_sonuc = None

    def ekle(self, baslik: str, neden: str, *parcalar, kurallar: Sequence[str] = (), esdeger: bool = True,
             ham: bool = False):
        parcalar = parcalar if ham else tuple(_gosterim(p) for p in parcalar)
        metin = " ".join(_duz(p) for p in parcalar)
        if self.adimlar and self.adimlar[-1]["metin"] == metin and parcalar:
            if kurallar:
                self.adimlar[-1]["kurallar"] = sorted(set(self.adimlar[-1]["kurallar"]) | set(kurallar))
            return
        tek = parcalar[0] if len(parcalar) == 1 and isinstance(parcalar[0], sp.Basic) else None
        self.adimlar.append({"grup": baslik.split(":")[0] if ":" in baslik else "",
            "baslik": baslik, "neden": neden, "metin": metin,
            "mathml": f"<math><mrow>{''.join(_mml(p) for p in parcalar)}</mrow></math>",
            "kurallar": list(kurallar), "esdeger": esdeger, "_nesne": tek,
        })


def _sirali(e):
    if e.is_Atom:
        return e
    if isinstance(e, sp.Add):
        return sp.Add(*[_sirali(a) for a in e.as_ordered_terms()], evaluate=False)
    if isinstance(e, sp.Mul):
        c, r = e.as_coeff_Mul()
        fs = [_sirali(a) for a in sp.Mul.make_args(r)]
        if c == 1:
            return fs[0] if len(fs) == 1 else sp.Mul(*fs, evaluate=False)
        return sp.Mul(c, *fs, evaluate=False)
    return e.func(*[_sirali(a) for a in e.args], evaluate=False)


def _hesapli_mi(e) -> bool:
    try:
        return sp.srepr(e.doit()) == sp.srepr(e)
    except Exception:
        return False


def _gosterim(p):
    if not isinstance(p, sp.Basic):
        return p
    if p.has(sp.log) and not isinstance(p, sp.core.relational.Relational):
        from .parse import loglari_topla
        q = loglari_topla(p)
        if q is not p:
            return q
    if isinstance(p, sp.core.relational.Relational):
        return p.func(_gosterim(p.lhs), _gosterim(p.rhs), evaluate=False)
    if p.is_Atom:
        return p
    if _hesapli_mi(p):
        return _sirali(p)
    return p.func(*[_gosterim(a) for a in p.args], evaluate=False)


def _sayi(v) -> str:
    return _duz(sp.nsimplify(v)) if v is not None else ""


def _toplam(terimler: List[sp.Expr]) -> sp.Expr:
    t = [x for x in terimler if x != 0]
    if not t:
        return sp.Integer(0)
    return t[0] if len(t) == 1 else sp.Add(*t, evaluate=False)


def _bolum(a, b) -> sp.Expr:
    return sp.Mul(a, sp.Pow(b, -1, evaluate=False), evaluate=False)


def _duzlestir(e: sp.Expr) -> sp.Expr:
    if e.is_Atom:
        return e
    args = [_duzlestir(a) for a in e.args]
    if isinstance(e, sp.Add):
        duz = []
        for a in args:
            duz.extend(a.args if isinstance(a, sp.Add) else [a])
        return sp.Add(*duz, evaluate=False)
    return e.func(*args, evaluate=False) if args != list(e.args) else e


def _donustur(e: sp.Expr, f, ebeveyn=None) -> sp.Expr:
    if e.is_Atom:
        return e
    args = [_donustur(a, f, e) for a in e.args]
    yeni = e.func(*args, evaluate=False) if args != list(e.args) else e
    r = f(yeni, ebeveyn)
    return yeni if r is None else r


def _dugumler(e):
    yield e
    if not e.is_Atom:
        for a in e.args:
            yield from _dugumler(a)


def _degisken(*ifadeler) -> sp.Symbol:
    s = set()
    for e in ifadeler:
        s |= e.free_symbols
    if len(s) != 1:
        raise CozulemezHata("Tek bilinmeyenli olmayan sorunun adımlarını henüz yazamıyorum.")
    return s.pop()


def _kume_satiri(S, x) -> List:
    if S is sp.S.EmptySet:
        return ["Çözüm yok"]
    if S == sp.S.Reals:
        return ["Her gerçek sayı çözüm"]
    if isinstance(S, sp.FiniteSet):
        out = []
        for i, v in enumerate(sorted(S, key=lambda v: float(v))):
            if i:
                out.append("veya")
            out.append(sp.Eq(x, v, evaluate=False))
        return out
    if isinstance(S, sp.Interval):
        a, b = S.start, S.end
        sol = "<" if S.left_open else "≤"
        sag = "<" if S.right_open else "≤"
        if a == -sp.oo:
            return [sp.Lt(x, b, evaluate=False) if S.right_open else sp.Le(x, b, evaluate=False)]
        if b == sp.oo:
            return [sp.Gt(x, a, evaluate=False) if S.left_open else sp.Ge(x, a, evaluate=False)]
        return [Zincir(a, sol, x, sag, b)]
    if isinstance(S, sp.Union):
        delik = sp.Complement(sp.S.Reals, S)
        if isinstance(delik, sp.FiniteSet) and delik:
            out = []
            for i, v in enumerate(sorted(delik, key=lambda v: float(v))):
                if i:
                    out.append("ve")
                out.append(sp.Ne(x, v, evaluate=False))
            return out
        out = []
        for i, p in enumerate(S.args):
            if i:
                out.append("veya")
            out.extend(_kume_satiri(p, x))
        return out
    if isinstance(S, sp.Complement) and S.args[0] == sp.S.Reals and isinstance(S.args[1], sp.FiniteSet):
        return [sp.Ne(x, v, evaluate=False) for v in S.args[1]]
    raise CozulemezHata("Çözüm kümesini yazamadım.")


def _parantez_var(*ifadeler) -> bool:
    for e in ifadeler:
        for n in _dugumler(e):
            if isinstance(n, (sp.Mul, sp.Pow)) and any(isinstance(a, sp.Add) and a.free_symbols for a in n.args):
                if isinstance(n, sp.Pow) and not (n.exp.is_Integer and n.exp > 1):
                    continue
                return True
    return False


def _parantez_nedeni(*ifadeler) -> Tuple[str, List[str]]:
    cumle, kural = [], []
    for e in ifadeler:
        for n in _dugumler(e):
            if isinstance(n, sp.Pow) and isinstance(n.base, sp.Add) and n.exp == 2 and "MR01" not in kural:
                cumle.append("(a + b)² = a² + 2ab + b²; ortadaki 2ab terimi atlanmaz, çünkü (a + b)² aslında (a + b)(a + b) demek.")
                kural.append("MR01")
            if isinstance(n, sp.Mul) and any(isinstance(a, sp.Add) for a in n.args):
                if sp.Integer(-1) in n.args and "MR09" not in kural:
                    cumle.append("Parantezin önündeki eksi, içerideki her terimin işaretini değiştirir.")
                    kural.append("MR09")
                elif sum(isinstance(a, sp.Add) for a in n.args) > 1 and "carpim" not in kural:
                    cumle.append("İki parantez çarpılırken birinin her terimi öbürünün her terimiyle çarpılır.")
                    kural.append("carpim")
                elif "MR10" not in kural and sp.Integer(-1) not in n.args:
                    cumle.append("Parantezin önündeki çarpan, içerideki her terimle çarpılır.")
                    kural.append("MR10")
    kural = [k for k in kural if k.startswith("MR")]
    return (" ".join(cumle) or "Parantezleri açıp çarpımları yapıyoruz."), kural


def _dogrusal(yol: Yol, L, R, op, x, ad: str = "") -> Tuple:
    on = f"{ad}: " if ad else ""
    La, Ra = sp.expand(L.doit()), sp.expand(R.doit())
    if _parantez_var(L, R):
        neden, kural = _parantez_nedeni(L, R)
        yol.ekle(on + "Parantezleri aç", neden, op(La, Ra, evaluate=False), kurallar=kural)
    try:
        pl, pr = sp.Poly(La, x), sp.Poly(Ra, x)
    except sp.PolynomialError as h:
        raise CozulemezHata("Birinci dereceden değil.") from h
    katsayi = [c for p in (pl, pr) for c in p.coeffs()]
    rasyonel = bool(katsayi) and all(sp.nsimplify(c).is_Rational for c in katsayi)
    payda = sp.ilcm(*[sp.fraction(sp.nsimplify(c))[1] for c in katsayi]) if rasyonel else 1
    if payda != 1:
        La, Ra = sp.expand(payda * La), sp.expand(payda * Ra)
        yol.ekle(on + "Paydalardan kurtul",
                 f"Paydaların ortak katı {payda}. İki tarafın tamamını {payda} ile çarpıyoruz. "
                 "Kesirli terimler kadar kesirsiz terimler de çarpılır; biri unutulursa denklem değişir.",
                 op(La, Ra, evaluate=False), kurallar=["MR22"])
        pl, pr = sp.Poly(La, x), sp.Poly(Ra, x)
    a1, b1 = pl.coeff_monomial(x), pl.coeff_monomial(1)
    a2, b2 = pr.coeff_monomial(x), pr.coeff_monomial(1)
    k, c = a1 - a2, b2 - b1
    if a2 != 0 or b1 != 0:
        sol = _toplam([sp.Mul(a1, x), sp.Mul(-a2, x)])
        sag = _toplam([b2, -b1])
        yol.ekle(on + "Terimleri topla",
                 "Bilinmeyenli terimleri sola, sayıları sağa alıyoruz. Karşıya geçen terimin işareti değişir: "
                 "aslında iki taraftan aynı terimi çıkarıyor ya da iki tarafa aynı terimi ekliyoruz.",
                 op(sol, sag, evaluate=False), kurallar=["MR14"])
        yol.ekle(on + "Hesapla", "Benzer terimleri toplayıp sayıları hesaplıyoruz.", op(k * x, c, evaluate=False))
    if k == 0:
        dogru = bool(op(0, c))
        yol.ekle(on + "Bilinmeyen kayboldu",
                 "Bilinmeyenli terimler birbirini götürdü. Geriye kalan sayısal ifade "
                 + ("her zaman doğru; demek ki her sayı çözüm." if dogru else "hiçbir zaman doğru değil; demek ki çözüm yok."),
                 op(0, c, evaluate=False))
        return ("hepsi",) if dogru else ("yok",)
    yeni = CEVIR[op] if (k < 0 and op is not sp.Eq) else op
    v = sp.nsimplify(c / k)
    if k != 1:
        neden = (f"Bilinmeyenin katsayısı {_sayi(k)}. İki tarafı {_sayi(k)} sayısına bölüyoruz; "
                 f"katsayı çıkarılmaz, bölünür ve bölünen {_sayi(c)}, bölen {_sayi(k)} olur.")
        kural = ["MR15", "MR16"]
        if yeni is not op:
            neden += " Negatif bir sayıya böldüğümüz için eşitsizliğin yönü ters döner."
            kural.append("MR17")
        yol.ekle(on + "Katsayıya böl", neden, yeni(x, _bolum(c, k), evaluate=False), kurallar=kural)
        yol.ekle(on + "Sadeleştir", "Bölmeyi yapıyoruz.", yeni(x, v, evaluate=False))
    if yeni in (sp.Le, sp.Ge):
        yol.adimlar[-1]["neden"] += f" İşaret '{OP[yeni]}' olduğu için {_sayi(v)} sayısı da çözüme dahil."
        yol.adimlar[-1]["kurallar"] = sorted(set(yol.adimlar[-1]["kurallar"]) | {"MR21"})
    elif yeni in (sp.Lt, sp.Gt):
        yol.adimlar[-1]["neden"] += f" İşaret kesin ('{OP[yeni]}') olduğu için {_sayi(v)} sayısının kendisi çözüm değil."
        yol.adimlar[-1]["kurallar"] = sorted(set(yol.adimlar[-1]["kurallar"]) | {"MR21"})
    return ("kok", yeni, v)


def _dogrusal_kume(sonuc, x):
    if sonuc[0] == "hepsi":
        return sp.S.Reals
    if sonuc[0] == "yok":
        return sp.S.EmptySet
    _, op, v = sonuc
    return _solution_set(op(x, v), x)


def _carpan_satiri(f, x):
    katsayi, liste = sp.factor_list(f, x)
    if len(liste) < 2 and not (len(liste) == 1 and liste[0][1] > 1):
        return None
    if any(sp.degree(p, x) > 2 for p, _ in liste):
        return None
    return katsayi, liste


def _polinom(yol: Yol, L, R, op, x, ad: str = ""):
    on = f"{ad}: " if ad else ""
    La, Ra = sp.expand(L.doit()), sp.expand(R.doit())
    f = sp.expand(La - Ra)
    d = sp.degree(f, x)
    if d <= 1:
        return _dogrusal_kume(_dogrusal(yol, L, R, op, x, ad), x)
    if _parantez_var(L, R):
        neden, kural = _parantez_nedeni(L, R)
        yol.ekle(on + "Parantezleri aç", neden, op(La, Ra, evaluate=False), kurallar=kural)
    p = sp.Poly(f, x)
    if d == 2:
        a, b, c = p.all_coeffs()
        if b == 0:
            return _kare_esit(yol, a, c, op, x, on)
    if Ra != 0:
        yol.ekle(on + "Hepsini bir tarafa topla",
                 "Sağ tarafı sıfır yapıyoruz. Bir çarpım ancak çarpanlarından biri sıfırsa sıfır olur; "
                 "bu kuralı kullanabilmek için öbür tarafta sıfır kalmalı.",
                 op(f, 0, evaluate=False), kurallar=["MR14"])
    if op is not sp.Eq:
        return _isaret(yol, f, op, x, on)
    if d == 2 and p.all_coeffs()[2] == 0:
        a, b, _ = p.all_coeffs()
        ic = sp.expand(a * x + b)
        yol.ekle(on + "Ortak çarpana al",
                 "İki terimde de x var; x'i dışarı alıyoruz. İki tarafı x'e bölmüyoruz: bölseydik x = 0 kökünü kaybederdik.",
                 sp.Eq(sp.Mul(x, ic, evaluate=False), 0, evaluate=False), kurallar=["MR19"])
        yol.ekle(on + "Her çarpanı sıfıra eşitle", "Bir çarpım sıfırsa çarpanlardan en az biri sıfırdır.",
                 sp.Eq(x, 0, evaluate=False), "veya", sp.Eq(ic, 0, evaluate=False))
        S = sp.FiniteSet(0, sp.nsimplify(-b / a))
        yol.ekle(on + "Kökler", "İkinci denklemi tek adımda çözüyoruz.", *_kume_satiri(S, x))
        return S
    cs = _carpan_satiri(f, x)
    if cs and all(sp.degree(q, x) == 1 for q, _ in cs[1]):
        katsayi, liste = cs
        neden = "İfadeyi çarpanlarına ayırıyoruz."
        if d == 2:
            a, b, c = p.all_coeffs()
            if a == 1:
                kokler = sorted(sp.solve(f, x), key=lambda v: float(v))
                if len(kokler) == 2:
                    m, n = -kokler[0], -kokler[1]
                    neden = f"Çarpımı {_sayi(c)}, toplamı {_sayi(b)} olan iki sayı arıyoruz: {_sayi(m)} ve {_sayi(n)}."
                else:
                    neden = "Bu ifade bir tam kare: (x − r)² biçiminde yazılıyor."
        yol.ekle(on + "Çarpanlarına ayır", neden, sp.Eq(sp.factor(f), 0, evaluate=False))
        parcalar = []
        for i, (q, _) in enumerate(liste):
            if i:
                parcalar.append("veya")
            parcalar.append(sp.Eq(q, 0, evaluate=False))
        yol.ekle(on + "Her çarpanı sıfıra eşitle", "Bir çarpım sıfırsa çarpanlardan en az biri sıfırdır.", *parcalar)
        S = sp.FiniteSet(*[sp.solve(q, x)[0] for q, _ in liste])
        yol.ekle(on + "Kökler", "Her küçük denklemi çözüyoruz.", *_kume_satiri(S, x))
        return S
    if d == 2:
        return _diskriminant(yol, *p.all_coeffs(), x, on)
    if cs:
        katsayi, liste = cs
        yol.ekle(on + "Çarpanlarına ayır", "Yüksek dereceli ifadeyi küçük parçalara bölüyoruz.",
                 sp.Eq(sp.factor(f), 0, evaluate=False))
        S = sp.EmptySet
        for q, _ in liste:
            S = S | _polinom(yol, q, sp.Integer(0), sp.Eq, x, ad=f"{_duz(q)} = 0")
        yol.ekle(on + "Kökleri birleştir", "Çarpanlardan gelen bütün gerçek kökler.", *_kume_satiri(S, x))
        return S
    raise CozulemezHata("Bu polinomu elle çarpanlarına ayıramıyorum.")


def _kare_esit(yol: Yol, a, c, op, x, on: str):
    k = sp.nsimplify(-c / a)
    yeni = CEVIR[op] if (a < 0 and op is not sp.Eq) else op
    neden = "x²'yi yalnız bırakıyoruz: sabiti karşıya alıp katsayıya bölüyoruz."
    if yeni is not op:
        neden += " Negatif sayıya böldüğümüz için eşitsizlik ters döner."
    yol.ekle(on + "x²'yi yalnız bırak", neden, yeni(x**2, k, evaluate=False))
    r = sp.sqrt(k) if k >= 0 else None
    if yeni is sp.Eq:
        if k < 0:
            yol.ekle(on + "Kök yok", "Bir gerçek sayının karesi negatif olamaz.", "Çözüm yok")
            return sp.S.EmptySet
        if k == 0:
            yol.ekle(on + "Tek kök", "Karesi sıfır olan tek sayı sıfırdır.", sp.Eq(x, 0, evaluate=False))
            return sp.FiniteSet(0)
        yol.ekle(on + "Karekök al",
                 f"Karesi {_sayi(k)} olan iki sayı var: {_sayi(r)} ve −{_sayi(r)}. Yalnız pozitif olanı yazmak bir kökü kaybettirir.",
                 sp.Eq(x, r, evaluate=False), "veya", sp.Eq(x, -r, evaluate=False), kurallar=["MR18"])
        return sp.FiniteSet(r, -r)
    S = _solution_set(yeni(x**2, k), x)
    if k > 0 and yeni in (sp.Lt, sp.Le):
        neden = (f"Karesi {_sayi(k)} sayısından küçük olan sayılar −{_sayi(r)} ile {_sayi(r)} arasındakilerdir. "
                 f"Yalnız x {OP[yeni]} {_sayi(r)} yazmak negatif tarafı unutmak olur: örneğin x = −{_sayi(r + 1)} de o eşitsizliği sağlar ama karesi büyüktür.")
        yol.ekle(on + "Aralığı yaz", neden, *_kume_satiri(S, x), kurallar=["MR23"])
    elif k > 0:
        yol.ekle(on + "Aralığı yaz", f"Karesi {_sayi(k)} sayısından büyük olanlar, −{_sayi(r)} sayısının solunda ve {_sayi(r)} sayısının sağında kalanlardır.",
                 *_kume_satiri(S, x), kurallar=["MR23"])
    else:
        yol.ekle(on + "Sonuç", "Bir sayının karesi hiçbir zaman negatif olmaz.", *_kume_satiri(S, x))
    return S


def _diskriminant(yol: Yol, a, b, c, x, on: str):
    A, B, C = sp.Symbol("a"), sp.Symbol("b"), sp.Symbol("c")
    yol.ekle(on + "Katsayıları oku", "Bu ifade tam sayılarla çarpanlarına ayrılmıyor; diskriminant kullanacağız.",
             sp.Eq(A, a, evaluate=False), ",", sp.Eq(B, b, evaluate=False), ",", sp.Eq(C, c, evaluate=False), esdeger=False)
    D = sp.Symbol("Δ")
    deger = b**2 - 4 * a * c
    yol.ekle(on + "Diskriminant",
             f"Δ = b² − 4ac formülü kökleri sayar: pozitifse iki, sıfırsa bir, negatifse hiç gerçek kök yok. Burada Δ = {_sayi(deger)}.",
             sp.Eq(D, sp.Add(sp.Pow(b, 2, evaluate=False), sp.Mul(-4, a, c, evaluate=False), evaluate=False), evaluate=False),
             esdeger=False)
    if deger < 0:
        yol.ekle(on + "Kök yok", "Δ negatif; gerçek sayılarda çözüm yok.", "Çözüm yok", esdeger=False)
        return sp.S.EmptySet
    if deger == 0:
        v = sp.nsimplify(-b / (2 * a))
        yol.ekle(on + "Çift kök", "Δ = 0 olduğu için tek kök var: x = −b / (2a).", sp.Eq(x, v, evaluate=False), esdeger=False)
        return sp.FiniteSet(v)
    k1 = sp.radsimp((-b + sp.sqrt(deger)) / (2 * a))
    k2 = sp.radsimp((-b - sp.sqrt(deger)) / (2 * a))
    yol.ekle(on + "Kök formülü", f"x = (−b ± √Δ) / (2a) formülünde b = {_sayi(b)}, Δ = {_sayi(deger)}, a = {_sayi(a)} koyuyoruz.",
             sp.Eq(x, k1, evaluate=False), "veya", sp.Eq(x, k2, evaluate=False), esdeger=False)
    return sp.FiniteSet(k1, k2)


def _isaret(yol: Yol, f, op, x, on: str):
    kokler = sorted([r for r in sp.solve(f, x) if r.is_real], key=lambda v: float(v))
    if kokler:
        parcalar = []
        for i, r in enumerate(kokler):
            if i:
                parcalar.append("veya")
            parcalar.append(sp.Eq(x, r, evaluate=False))
        yol.ekle(on + "Kökleri bul", "Önce ifadeyi sıfır yapan değerleri buluyoruz; işaret yalnız bu noktalarda değişebilir.",
                 *parcalar, esdeger=False)
    S = _solution_set(op(f, 0), x)
    a = sp.Poly(f, x).LC()
    if sp.degree(f, x) == 2:
        neden = (f"Baş katsayı {_sayi(a)} {'pozitif' if a > 0 else 'negatif'}: ifade kökler arasında "
                 f"{'negatif' if a > 0 else 'pozitif'}, dışında {'pozitif' if a > 0 else 'negatif'}.")
    else:
        neden = "Kökler sayı doğrusunu aralıklara ayırıyor; her aralıktan bir sayı deneyip işareti buluyoruz."
    if not kokler:
        neden = "İfadenin gerçek kökü yok; işareti hiç değişmez. Herhangi bir sayı deneyip işaretini buluyoruz."
    yol.ekle(on + "İşaret incelemesi", neden, *_kume_satiri(S, x), esdeger=False,
             kurallar=["MR21", "MR23"] if sp.degree(f, x) == 2 else ["MR21"])
    return S


def _yalniz_birak(yol: Yol, L, R, op, g, ad: str):
    alt = Yol()
    sonuc = _dogrusal(alt, L, R, op, g)
    for a in alt.adimlar:
        a["baslik"] = f"{ad}: {a['baslik']}"
        a["esdeger"] = True
    yol.adimlar.extend(alt.adimlar)
    return sonuc


def _mutlak(yol: Yol, L, R, op, x):
    absler = [n for n in _dugumler(L.doit() - R.doit()) if isinstance(n, sp.Abs)]
    if len({a for a in absler}) != 1:
        raise CozulemezHata("Birden fazla mutlak değer içeren sorunun adımlarını henüz yazamıyorum.")
    g = absler[0]
    A = g.args[0]
    if sp.degree(sp.expand(A), x) != 1:
        raise CozulemezHata("Mutlak değerin içi birinci dereceden değil.")
    Le, Re = L.doit(), R.doit()
    if not (Le == g and Re.is_number):
        s = _yalniz_birak(yol, L, R, op, g, "Mutlak değeri yalnız bırak")
        if s[0] != "kok":
            return sp.S.Reals if s[0] == "hepsi" else sp.S.EmptySet
        _, op, v = s
    else:
        v = sp.nsimplify(Re)
    if op is sp.Eq:
        if v < 0:
            yol.ekle("Kök yok", "Mutlak değer bir uzaklıktır; negatif olamaz.", "Çözüm yok")
            return sp.S.EmptySet
        if v == 0:
            yol.ekle("Tek durum", "Uzaklığı sıfır olan tek sayı sıfırdır.", sp.Eq(A, 0, evaluate=False))
            return _dogrusal_kume(_dogrusal(yol, A, sp.Integer(0), sp.Eq, x, "Durum"), x)
        yol.ekle("İki durum",
                 f"Mutlak değeri {_sayi(v)} olan iki sayı var: {_sayi(v)} ve −{_sayi(v)}. Yalnız birini yazmak bir çözümü kaybettirir.",
                 sp.Eq(A, v, evaluate=False), "veya", sp.Eq(A, -v, evaluate=False), kurallar=["MR20"], esdeger=False)
        S1 = _dogrusal_kume(_dogrusal(yol, A, v, sp.Eq, x, "1. durum"), x)
        S2 = _dogrusal_kume(_dogrusal(yol, A, -v, sp.Eq, x, "2. durum"), x)
        S = S1 | S2
        yol.ekle("Sonuç", "İki durumun çözümlerini birlikte yazıyoruz.", *_kume_satiri(S, x), esdeger=False)
        return S
    if op in (sp.Lt, sp.Le):
        if v < 0 or (v == 0 and op is sp.Lt):
            yol.ekle("Çözüm yok", "Mutlak değer negatif bir sayıdan küçük olamaz.", "Çözüm yok", esdeger=False)
            return sp.S.EmptySet
        s = "<" if op is sp.Lt else "≤"
        yol.ekle("Aralığa çevir", f"Uzaklığı {_sayi(v)} sayısından küçük olan sayılar −{_sayi(v)} ile {_sayi(v)} arasındadır.",
                 Zincir(-v, s, A, s, v), kurallar=["MR20"], esdeger=False)
        p, q = sp.Poly(sp.expand(A), x).all_coeffs()
        yol.ekle("Sabiti çıkar", f"Üç taraftan da {_sayi(q)} çıkarıyoruz.", Zincir(-v - q, s, p * x, s, v - q), esdeger=False)
        alt, ust = sp.nsimplify((-v - q) / p), sp.nsimplify((v - q) / p)
        if p < 0:
            alt, ust = ust, alt
        S = _solution_set(op(sp.Abs(A), v), x)
        neden = f"Üç tarafı {_sayi(p)} sayısına bölüyoruz." + (" Negatif sayıya böldüğümüz için işaretler döner." if p < 0 else "")
        yol.ekle("Katsayıya böl", neden, *_kume_satiri(S, x), esdeger=False, kurallar=["MR17"] if p < 0 else [])
        return S
    s = sp.Lt if op is sp.Gt else sp.Le
    yol.ekle("İki durum", f"Uzaklığı {_sayi(v)} sayısından büyük olan sayılar ya −{_sayi(v)} sayısının solunda ya da {_sayi(v)} sayısının sağındadır.",
             s(A, -v, evaluate=False), "veya", op(A, v, evaluate=False), kurallar=["MR20"], esdeger=False)
    S1 = _dogrusal_kume(_dogrusal(yol, A, -v, s, x, "1. durum"), x)
    S2 = _dogrusal_kume(_dogrusal(yol, A, v, op, x, "2. durum"), x)
    S = S1 | S2
    yol.ekle("Sonuç", "İki durumun çözümlerini birlikte yazıyoruz.", *_kume_satiri(S, x), esdeger=False)
    return S


def _kokler_icinde_x(e, x):
    return [n for n in _dugumler(e) if isinstance(n, sp.Pow) and n.exp == sp.Rational(1, 2) and n.has(x)]


def _koklu(yol: Yol, L, R, x):
    f = sp.expand(L.doit() - R.doit())
    kk = list({n for n in _kokler_icinde_x(f, x)})
    if len(kk) != 1:
        raise CozulemezHata("Birden fazla köklü terimi olan denklemin adımlarını henüz yazamıyorum.")
    s = kk[0]
    try:
        p = sp.Poly(f, s)
    except sp.PolynomialError as h:
        raise CozulemezHata("Kök yalnız bırakılamıyor.") from h
    if p.degree() != 1:
        raise CozulemezHata("Kök yalnız bırakılamıyor.")
    k, m = p.all_coeffs()
    B = sp.expand(-m / k)
    if not (L.doit() == s and sp.expand(R.doit()) == B):
        yol.ekle("Kökü yalnız bırak", "Köklü terimi bir tarafta tek başına bırakıyoruz.", sp.Eq(s, B, evaluate=False))
    A = s.base
    yol.ekle("İki tarafın karesini al",
             "Kökten kurtulmak için iki tarafın karesini alıyoruz. Bu adım denkliği bozabilir: karesi alınınca "
             "yanlış kökler eklenebilir. O yüzden bulduğumuz her adayı en sonda ilk denklemde deneyeceğiz.",
             sp.Eq(A, sp.expand(B**2), evaluate=False), esdeger=False)
    adaylar = _polinom(yol, A, sp.expand(B**2), sp.Eq, x, "Kare alınmış denklem")
    if not isinstance(adaylar, sp.FiniteSet):
        raise CozulemezHata("Kare alınmış denklemin sonlu kökü yok.")
    tut, at = [], []
    for r in adaylar:
        sol_d, sag_d = sp.nsimplify(L.doit().subs(x, r)), sp.nsimplify(R.doit().subs(x, r))
        (tut if sp.simplify(sol_d - sag_d) == 0 else at).append((r, sol_d, sag_d))
    neden = " ".join(f"x = {_sayi(r)} için sol {_sayi(a)}, sağ {_sayi(b)}: {'tutuyor' if (r, a, b) in tut else 'tutmuyor, atılır'}."
                     for r, a, b in tut + at)
    S = sp.FiniteSet(*[r for r, _, _ in tut])
    yol.ekle("Adayları dene", neden, *_kume_satiri(S, x), esdeger=False)
    return S


def _taban_us(e):
    if isinstance(e, sp.Pow) and e.base.is_Integer and e.base > 1:
        pp = sp.perfect_power(int(e.base))
        return (sp.Integer(pp[0]), pp[1] * e.exp) if pp else (e.base, e.exp)
    if e.is_Rational and e > 0:
        n, d = sp.fraction(e)
        if d == 1 and n > 1:
            pp = sp.perfect_power(int(n))
            return (sp.Integer(pp[0]), sp.Integer(pp[1])) if pp else (n, sp.Integer(1))
        if n == 1 and d > 1:
            pp = sp.perfect_power(int(d))
            return (sp.Integer(pp[0]), -sp.Integer(pp[1])) if pp else (d, sp.Integer(-1))
        if e == 1:
            return (None, sp.Integer(0))
    return None


def _ustel(yol: Yol, L, R, x):
    sol, sag = _taban_us(L.doit()), _taban_us(R.doit())
    if not sol or not sag:
        return _ustel_log(yol, L.doit(), R.doit(), x)
    t = sol[0] or sag[0]
    if (sol[0] and sol[0] != t) or (sag[0] and sag[0] != t):
        return _ustel_log(yol, L.doit(), R.doit(), x)
    e1, e2 = sp.expand(sol[1]), sp.expand(sag[1])
    yol.ekle("Aynı tabana yaz", f"İki tarafı da {t} tabanında yazıyoruz. Sıfırıncı kuvvet 1, negatif üs ise ters demektir.",
             sp.Eq(sp.Pow(t, e1, evaluate=False), sp.Pow(t, e2, evaluate=False), evaluate=False), kurallar=["MR06", "MR08"],
             esdeger=False)
    yol.ekle("Üsleri eşitle", "Tabanlar aynı ve 1'den farklıysa, eşitlik ancak üsler eşitse sağlanır.",
             sp.Eq(e1, e2, evaluate=False), esdeger=False)
    return _bagint_coz(yol, sp.Eq(e1, e2, evaluate=False), x, ust=False)


def _ustel_log(yol: Yol, L, R, x):
    from .parse import Log
    if L.has(x) and not R.has(x):
        us, c = L, R
    elif R.has(x) and not L.has(x):
        us, c = R, L
    else:
        raise CozulemezHata("İki taraf aynı tabana getirilemiyor.")
    if not (isinstance(us, sp.Pow) and us.base.is_number and us.base > 0 and us.base != 1 and us.exp.has(x)):
        raise CozulemezHata("Üstel denklem aynı tabana getirilemiyor.")
    if not (c.is_number and c.is_real):
        raise CozulemezHata("Üstel denklem aynı tabana getirilemiyor.")
    b, g = us.base, us.exp
    if c <= 0:
        yol.ekle("Değer aralığı", f"Pozitif bir tabanın her kuvveti pozitiftir; {_duz(us)} hiçbir zaman {_sayi(c)} olamaz.",
                 "Ç = ∅", esdeger=False)
        return sp.S.EmptySet
    yol.ekle("Logaritma al", f"{_sayi(c)} sayısı {_sayi(b)} tabanının tam kuvveti değil. İki tarafın {_sayi(b)} tabanında "
             f"logaritmasını alıyoruz: b^m = c ise m = log_b(c).", sp.Eq(g, Log(c, b), evaluate=False), kurallar=["MR34"],
             esdeger=False)
    return _bagint_coz(yol, sp.Eq(g, Log(c, b), evaluate=False), x, ust=False)


def _rasyonel(yol: Yol, L, R, op, x):
    if op is not sp.Eq:
        S = _solution_set(op(L, R), x)
        f = sp.together(L.doit() - R.doit())
        yol.ekle("Tek kesre topla", "Her şeyi bir tarafa alıp tek kesir yapıyoruz.", op(f, 0, evaluate=False))
        yol.ekle("İşaret tablosu", "Payı ve paydayı sıfır yapan noktalar sayı doğrusunu aralıklara böler. "
                 "Her aralıkta bir sayı deneyip kesrin işaretini buluyoruz. Paydayı sıfır yapan nokta asla çözüme girmez.",
                 *_kume_satiri(S, x), esdeger=False)
        return S
    terimler = list(sp.Add.make_args(sp.expand(L.doit()))) + list(sp.Add.make_args(sp.expand(R.doit())))
    D = sp.factor(sp.lcm([sp.denom(sp.together(t)) for t in terimler]))
    yasak = sorted({r for r in sp.solve(D, x) if r.is_real}, key=lambda v: float(v))
    yol.ekle("Paydayı sıfır yapanları ayır", "Sıfıra bölme tanımsız. Bu değerler, sonunda çıksa bile çözüm olamaz.",
             *[p for i, r in enumerate(yasak) for p in ([","] if i else []) + [sp.Ne(x, r, evaluate=False)]], esdeger=False)
    P, Q = sp.expand(sp.cancel(L.doit() * D)), sp.expand(sp.cancel(R.doit() * D))
    yol.ekle("Ortak paydayla çarp", f"İki tarafı ortak payda {_duz(D)} ile çarpıyoruz; her terim çarpılır.",
             sp.Eq(P, Q, evaluate=False), esdeger=False, kurallar=["MR22"])
    aday = _polinom(yol, P, Q, sp.Eq, x, "Paydasız denklem")
    if not isinstance(aday, sp.FiniteSet) or aday is sp.S.EmptySet:
        aday = aday - sp.FiniteSet(*yasak)
        yol.ekle("Yasak değerleri çıkar", "Paydayı sıfır yapan değerleri çözüm kümesinden atıyoruz.", *_kume_satiri(aday, x), esdeger=False)
        return aday
    S = sp.FiniteSet(*[r for r in aday if r not in yasak])
    atilan = [r for r in aday if r in yasak]
    neden = ("Bulunan " + ", ".join(_sayi(r) for r in atilan) + " paydayı sıfır yapıyor; atılır." if atilan
             else "Bulunan değerler paydayı sıfır yapmıyor; hepsi geçerli.")
    yol.ekle("Yasak değerleri kontrol et", neden, *_kume_satiri(S, x), esdeger=False)
    return S


def _bagint_coz(yol: Yol, R, x, ust: bool = True, kosullar=()):
    L, Rr, op = R.lhs, R.rhs, R.func
    if _trig_dugumleri(L, x) or _trig_dugumleri(Rr, x):
        return _trig(yol, L, Rr, op, x, kosullar)
    if _log_dugumleri(L, x) or _log_dugumleri(Rr, x):
        return _logaritma(yol, L, Rr, op, x)
    f = L.doit() - Rr.doit()
    if f.has(sp.Abs):
        return _mutlak(yol, L, Rr, op, x)
    if _kokler_icinde_x(f, x):
        if op is not sp.Eq:
            raise CozulemezHata("Köklü eşitsizliklerin adımlarını henüz yazamıyorum.")
        return _koklu(yol, L, Rr, x)
    if any(isinstance(n, sp.Pow) and n.exp.has(x) for n in _dugumler(f)):
        if op is not sp.Eq:
            raise CozulemezHata("Üstel eşitsizliklerin adımlarını henüz yazamıyorum.")
        return _ustel(yol, L, Rr, x)
    if any(isinstance(n, sp.Pow) and n.exp.is_negative and n.base.has(x) for n in _dugumler(f)):
        return _rasyonel(yol, L, Rr, op, x)
    try:
        sp.Poly(sp.expand(f), x)
    except sp.PolynomialError as h:
        raise CozulemezHata("Bu denklem türünün adımlarını henüz yazamıyorum.") from h
    return _polinom(yol, L, Rr, op, x)


def _sayisal(yol: Yol, E):
    def hazir(a):
        return a.is_Atom or (isinstance(a, sp.Pow) and a.exp == -1 and a.base.is_Atom)

    cur = E
    for _ in range(12):
        if cur.is_Atom:
            break
        yapilan, kurallar = [], set()

        def seviye(e, kok=False):
            if hazir(e) and not (kok and not e.is_Atom):
                return e
            if all(hazir(a) for a in e.args):
                v = e.doit()
                if isinstance(e, sp.Pow) and e.exp.is_Integer and e.exp > 1:
                    yapilan.append(f"{_duz(e)} = " + "·".join([_duz(e.base)] * int(e.exp)) + f" = {_duz(v)}")
                    kurallar.add("MR07")
                elif isinstance(e, sp.Pow) and e.exp == 0:
                    yapilan.append(f"{_duz(e)} = 1")
                    kurallar.add("MR08")
                elif isinstance(e, sp.Pow) and e.exp.is_negative:
                    yapilan.append(f"{_duz(e)} = 1/{_duz(e.base ** -e.exp)} = {_duz(v)}")
                    kurallar.add("MR06")
                elif isinstance(e, sp.Add) and any(not a.is_Integer for a in e.args) and not any(a.is_Float for a in e.args):
                    yapilan.append(f"{_duz(e)}: paydaları eşitleyip topluyoruz = {_duz(v)}")
                    kurallar.add("MR12")
                elif isinstance(e, sp.Mul) and any(isinstance(a, sp.Pow) and a.exp == -1 and a.base == 100 for a in e.args):
                    yapilan.append(f"yüzde {_duz([a for a in e.args if a != sp.Pow(100, -1, evaluate=False)][0])}, "
                                   f"yüzde birlik parçalar demektir: {_duz(e)} = {_duz(v)}")
                    kurallar.add("MR26")
                elif isinstance(e, sp.Mul) and sum(1 for a in e.args if a.is_Float) >= 2:
                    yapilan.append(f"{_duz(e)}: virgül yokmuş gibi çarpıp sonuçta çarpanlardaki toplam ondalık basamak "
                                   f"kadar basamak ayırıyoruz = {_duz(v)}")
                    kurallar.add("MR27")
                elif isinstance(e, sp.Mul) and -1 in e.args and any(a.is_Number and a.is_negative for a in e.args if a != -1):
                    yapilan.append(f"{_duz(e)}: eksinin eksisi artıdır = {_duz(v)}")
                    kurallar.add("MR28")
                else:
                    yapilan.append(f"{_duz(e)} = {_duz(v)}")
                if isinstance(e, sp.Pow) and e.exp == sp.Rational(1, 2):
                    kurallar.add("MR02")
                return v
            return e.func(*[seviye(a) for a in e.args], evaluate=False)

        ozel = _ortaokul_notu(cur)
        if ozel:
            kurallar.add(ozel[0])
        yeni = seviye(cur, kok=True)
        if _duz(yeni) == _duz(cur):
            yeni = cur.doit()
            yapilan.append(f"{_duz(cur)} = {_duz(yeni)}")
        neden = "İşlem sırası: önce parantez içi ve üsler, sonra çarpma ve bölme, en son toplama ve çıkarma. Bu turda: " + "; ".join(yapilan) + "."
        if "MR02" in kurallar:
            neden += " Kökün içi önce hesaplanır; √(a + b), √a + √b değildir."
        if ozel:
            neden += " " + ozel[1]
        if isinstance(cur, sp.Add) and any(isinstance(a, sp.Mul) for a in cur.args) and "MR29" not in kurallar:
            kurallar.add("MR29")
        yol.ekle("İşlem sırası", neden, yeni, kurallar=sorted(kurallar))
        cur = yeni
    return cur


def _kesir(e):
    if e.is_Rational and not e.is_Integer:
        return True
    return isinstance(e, sp.Mul) and len(e.args) == 2 and any(isinstance(a, sp.Pow) and a.exp == -1 and a.base.is_Integer
                                                              for a in e.args) and all(a.is_Integer or isinstance(a, sp.Pow)
                                                                                       for a in e.args)


def _ortaokul_notu(e) -> Optional[Tuple[str, str]]:
    for n in sp.preorder_traversal(e):
        if isinstance(n, sp.Mul):
            bolen = [a for a in n.args if isinstance(a, sp.Pow) and a.exp == -1 and _kesir(a.base)]
            if bolen:
                return "MR25", "Kesre bölmek, o kesrin tersiyle çarpmaktır: ikinci kesir ters çevrilir, birinci olduğu gibi kalır."
            tam = [a for a in n.args if a.is_Integer and a not in (1, -1)]
            ters = [a for a in n.args if isinstance(a, sp.Pow) and a.exp == -1 and a.base.is_Integer]
            if tam and (any(_kesir(a) for a in n.args) or (ters and (1 in n.args or len(tam) >= 1) and len(n.args) >= 3)):
                return "MR24", "Bir tam sayı kesirle çarpılırken yalnız pay çarpılır; payda değişmez."
        if isinstance(n, sp.Mul) and n.args and n.args[0] == -1 and any(isinstance(a, sp.Pow) and a.base.is_Integer
                                                                        and a.base > 0 and a.exp == 2 for a in n.args):
            return "MR31", "−a² ifadesinde üs yalnız a'ya aittir: −2² = −(2·2) = −4. (−2)² ise 4'tür."
    return None


def _ifade_coz(yol: Yol, E) -> sp.Expr:
    if not E.free_symbols:
        return _sayisal(yol, E)
    cur = E

    kok_ici = []

    def sayilar(n, eb):
        if isinstance(n, sp.Add) and not n.free_symbols and isinstance(eb, sp.Pow) and all(a.is_Number for a in n.args):
            kok_ici.append(n)
            return n.doit()
        return None
    yeni = _donustur(cur, sayilar)
    if _duz(yeni) != _duz(cur):
        yol.ekle("Önce içeriyi hesapla", "Kökün ya da parantezin içindeki sayıları önce topluyoruz; √(a + b), √a + √b değildir.",
                 yeni, kurallar=["MR02"])
        cur = yeni

    gerekce, kural = [], []

    def not_al(cumle, k):
        if k not in kural:
            gerekce.append(cumle)
            kural.append(k)

    def usler(n, eb):
        if isinstance(n, sp.Pow) and not (isinstance(n.base, sp.Add) and n.base.free_symbols):
            if n.exp == -1 and isinstance(eb, sp.Mul):
                return None
            v = n.doit()
            if _duz(v) == _duz(n):
                return None
            if n.exp == 0:
                not_al("Sıfırdan farklı her sayının sıfırıncı kuvveti 1'dir.", "MR08")
            elif n.exp.is_number and n.exp < 0:
                not_al("Negatif üs sayıyı negatif yapmaz, tersini alır: a⁻ⁿ = 1/aⁿ.", "MR06")
            elif isinstance(n.base, sp.Pow):
                not_al("Kuvvetin kuvvetinde üsler çarpılır: (aᵐ)ⁿ = aᵐⁿ.", "MR04")
            elif isinstance(n.base, sp.Mul):
                not_al("Çarpımın kuvveti her çarpana gider: (ab)ⁿ = aⁿbⁿ.", "MR05")
            elif n.base.is_Number:
                not_al("aⁿ, a'nın n kez kendisiyle çarpımıdır; a·n değildir.", "MR07")
            return v
        if isinstance(n, sp.Mul) and not any(isinstance(a, sp.Add) for a in n.args):
            v = n.doit()
            if _duz(v) != _duz(n) and sum(1 for a in n.args if a.free_symbols) > 1:
                not_al("Aynı tabanlı kuvvetler çarpılırken üsler toplanır: aᵐ·aⁿ = aᵐ⁺ⁿ.", "MR03")
                return v
        return None
    yeni = _donustur(cur, usler)
    if _duz(yeni) != _duz(cur):
        yol.ekle("Üs kurallarını uygula", " ".join(gerekce), yeni, kurallar=kural)
        cur = yeni

    def formul(n, eb):
        if isinstance(n, sp.Pow) and n.exp == 2 and isinstance(n.base, sp.Add) and len(n.base.args) == 2 and n.base.free_symbols:
            a, b = n.base.args
            return sp.Add(sp.Pow(a, 2, evaluate=False), sp.Mul(2, a, b, evaluate=False), sp.Pow(b, 2, evaluate=False), evaluate=False)
        return None
    yeni = _duzlestir(_donustur(cur, formul))
    if _duz(yeni) != _duz(cur):
        yol.ekle("Tam kare formülü", "(a + b)² = a² + 2ab + b². Ortadaki 2ab terimi atlanmaz; (a + b)² aslında (a + b)(a + b) demek.",
                 yeni, kurallar=["MR01"])
        cur = yeni

    if _parantez_var(cur):
        neden, kural = _parantez_nedeni(cur)

        def ac(n, eb):
            if isinstance(n, (sp.Mul, sp.Pow)) and any(isinstance(a, sp.Add) and a.free_symbols for a in n.args):
                if isinstance(n, sp.Pow) and not (n.exp.is_Integer and n.exp > 1):
                    return None
                if sp.denom(n.doit()).has(*n.free_symbols):
                    return None
                return _sirali(sp.expand(n.doit()))
            return None
        yeni = _duzlestir(_donustur(cur, ac))
        if _duz(yeni) != _duz(cur):
            yol.ekle("Parantezleri aç", neden, yeni, kurallar=kural)
            cur = yeni

    deger = cur.doit()
    if sp.denom(sp.together(deger)).free_symbols:
        t = sp.together(deger)
        if isinstance(cur, sp.Add) and _duz(t) != _duz(cur):
            yol.ekle("Ortak payda", "Kesirleri toplamak için paydaları eşitliyoruz; pay ile pay, payda ile payda toplanmaz.",
                     t, kurallar=["MR12"])
        n, d = sp.fraction(t)
        fn, fd = sp.factor(n), sp.factor(d)
        carp = _bolum(fn, fd)
        if _duz(carp) != _duz(t) and (fn != sp.expand(n) or fd != sp.expand(d)):
            yol.ekle("Çarpanlarına ayır", "Sadeleştirme yalnız çarpanlar arasında yapılır; önce pay ve paydayı çarpanlarına ayırıyoruz.",
                     carp, kurallar=["MR13"])
        son = sp.factor(sp.cancel(t))
        if _duz(son) != _duz(carp):
            kayip = tanim_kaybi(E.doit(), son)
            x = sorted(son.free_symbols | E.free_symbols, key=str)[0]
            kosul = ", ".join(f"{x} ≠ {_sayi(r)}" for r in kayip)
            neden = "Pay ve paydadaki ortak çarpanı sadeleştiriyoruz. Toplamın içindeki tek bir terim sadeleşmez, yalnız çarpanlar sadeleşir."
            if kosul:
                neden += f" Sadeleşen çarpan sıfır olamayacağı için sonuç yalnız {kosul} için geçerli."
            yol.ekle("Sadeleştir", neden, son, kurallar=["MR13", "MR11"])
            cur = son
        return cur

    cur = _aci_donustur(yol, cur)
    cur = _log_ac(yol, cur)
    deger = cur.doit()

    son = sp.expand(deger)
    if _duz(_gosterim(son)) != _duz(_gosterim(cur)):
        onceki = [t.doit() for t in sp.Add.make_args(_duzlestir(cur))]
        gruplar: Dict[sp.Expr, int] = {}
        for t in onceki:
            gruplar[t.as_coeff_Mul()[1]] = gruplar.get(t.as_coeff_Mul()[1], 0) + 1
        kural = ["MR30"] if any(n >= 2 and k.free_symbols for k, n in gruplar.items()) and any(
            not t.free_symbols for t in onceki) else []
        neden = "Aynı kuvvetten terimlerin katsayılarını topluyoruz; sayıları da kendi aralarında."
        if kural:
            neden += " Sayı ile harfli terim birbirine eklenmez; 4 + 7x, 11x değildir."
        yol.ekle("Benzer terimleri topla", neden, son, kurallar=kural)
        cur = son
    return cur


def _aci_donustur(yol: Yol, cur):
    from .parse import Derece
    hedef = [n for n in sp.preorder_traversal(cur) if isinstance(n, (sp.sin, sp.cos)) and isinstance(n.args[0], sp.Add)
             and any(not a.free_symbols for a in n.args[0].args) and n.free_symbols]
    if not hedef:
        return cur
    acik, son = {}, {}
    for n in hedef:
        a = sp.Add(*[t for t in n.args[0].args if t.free_symbols])
        b = sp.Add(*[t for t in n.args[0].args if not t.free_symbols])
        bd = b.doit()
        if _ozel_aci(sp.sin, sp.sin(bd)) is None and _ozel_aci(sp.cos, sp.cos(bd)) is None:
            continue
        sa, ca = sp.sin(a), sp.cos(a)
        sb, cb = sp.sin(b, evaluate=False), sp.cos(b, evaluate=False)
        if isinstance(n, sp.sin):
            acik[n] = sp.Add(sp.Mul(sa, cb, evaluate=False), sp.Mul(ca, sb, evaluate=False), evaluate=False)
        else:
            acik[n] = sp.Add(sp.Mul(ca, cb, evaluate=False), sp.Mul(-1, sa, sb, evaluate=False), evaluate=False)
        son[n] = sp.simplify(n.func(a + bd))
    if not acik:
        return cur
    ara = cur.xreplace(acik)
    yol.ekle("Toplam açı formülü", "sin(a + b) = sin a·cos b + cos a·sin b ve cos(a + b) = cos a·cos b − sin a·sin b. "
             "Trigonometrik fonksiyon toplama dağılmaz: sin(a + b), sin a + sin b değildir.", ara, kurallar=["MR36"],
             esdeger=False, ham=True)
    yeni = cur.xreplace(son)
    degerler = ", ".join(sorted({f"{f.__name__}({_duz(b)}) = {_duz(f(b.doit()))}" for n in acik
                                 for f, b in ((sp.sin, sp.Add(*[t for t in n.args[0].args if not t.free_symbols])),
                                              (sp.cos, sp.Add(*[t for t in n.args[0].args if not t.free_symbols])))}))
    yol.ekle("Özel açıların değerleri", f"Özel açıların değerlerini yazıyoruz: {degerler}.", yeni)
    return yeni


def _log_ac(yol: Yol, cur):
    from .parse import Log
    logs = [n for n in sp.preorder_traversal(cur) if isinstance(n, Log)]
    if not logs:
        return cur
    acik = {}

    def ac(n):
        a, b = n.args
        if isinstance(a, sp.Mul):
            pay = [f for f in a.args if not (isinstance(f, sp.Pow) and f.exp == -1)]
            payda = [f.base for f in a.args if isinstance(f, sp.Pow) and f.exp == -1]
            parca = [ac(Log(f, b)) for f in pay] + [sp.Mul(-1, ac(Log(f, b)), evaluate=False) for f in payda]
            return sp.Add(*parca, evaluate=False)
        if isinstance(a, sp.Pow) and a.exp.is_number and a.base.free_symbols:
            return sp.Mul(a.exp, Log(a.base, b), evaluate=False)
        return n
    for n in logs:
        if ac(n) is not n:
            acik[n] = ac(n)
    with sp.evaluate(False):
        ara = _duzlestir(cur.xreplace(acik)) if acik else cur
    if acik:
        yol.ekle("Logaritma kuralları", "Çarpımın logaritması logaritmaların toplamıdır: log(m·n) = log m + log n; bölümde "
                 "çıkarılır. Üs katsayı olarak öne gelir: log(mᵏ) = k·log m. Toplamın logaritması ise ayrılmaz.",
                 ara, kurallar=["MR34", "MR35"], ham=True)
    sayisal = {n: n.doit() for n in sp.preorder_traversal(ara) if isinstance(n, Log) and not n.free_symbols}
    sayisal = {n: sp.nsimplify(sp.simplify(v)) for n, v in sayisal.items()}
    sayisal = {n: v for n, v in sayisal.items() if v.is_Rational}
    if sayisal:
        neden = "Sayıların logaritmasını hesaplıyoruz: " + ", ".join(
            f"{_duz(n)} = {_sayi(v)} çünkü {_duz(n.args[1])}^{_sayi(v)} = {_duz(n.args[0])}" for n, v in sayisal.items()) + "."
        with sp.evaluate(False):
            ara = _duzlestir(ara.xreplace(sayisal))
        yol.ekle("Logaritmayı hesapla", neden, ara, ham=True)
    return ara


TRIG = (sp.sin, sp.cos, sp.tan, sp.cot)
PAYDA_TAMAM = {1, 2, 3, 4, 6}


def _trig_dugumleri(f, x):
    return {n for n in sp.preorder_traversal(f) if isinstance(n, TRIG) and n.args[0].has(x)}


def _derece_mi(*nesneler) -> bool:
    from .parse import Derece
    return any(isinstance(n, Derece) for o in nesneler for n in sp.preorder_traversal(o))


def _aci(v, derece: bool):
    from .parse import Derece
    v = sp.nsimplify(v)
    if derece:
        return Derece(sp.nsimplify(v * 180 / sp.pi))
    return v


def _ozel_aci(F, v):
    if F is sp.sin:
        a = sp.asin(v)
    elif F is sp.cos:
        a = sp.acos(v)
    elif F is sp.tan:
        a = sp.atan(v)
    else:
        a = sp.pi / 2 if v == 0 else sp.atan(1 / v)
    oran = sp.nsimplify(a / sp.pi)
    if not oran.is_Rational or oran.q not in PAYDA_TAMAM:
        return None
    return a


def _aile(bas, periyot, k, derece: bool):
    from .parse import Derece
    bas = sp.nsimplify(bas)
    if derece:
        b = Derece(sp.nsimplify(bas * 180 / sp.pi))
        t = sp.Mul(k, Derece(sp.nsimplify(periyot * 180 / sp.pi)), evaluate=False)
    else:
        b = bas
        c = sp.nsimplify(periyot / sp.pi)
        t = sp.Mul(k, sp.pi, evaluate=False) if c == 1 else sp.Mul(c, k, sp.pi, evaluate=False)
    if bas == 0:
        return t
    return sp.Add(b, t, evaluate=False)


def _trig(yol: Yol, L, R, op, x, kosullar=()):
    from .parse import Derece
    if op is not sp.Eq:
        raise CozulemezHata("Trigonometrik eşitsizliklerin adımlarını henüz yazamıyorum.")
    f = L.doit() - R.doit()
    dugum = _trig_dugumleri(f, x)
    if len(dugum) != 1:
        raise CozulemezHata("Birden çok farklı trigonometrik terim var; bu türü henüz yazamıyorum.")
    t = dugum.pop()
    F, u = t.func, t.args[0]
    T = sp.Dummy("T")
    g = sp.expand(f.subs(t, T))
    if g.has(x):
        raise CozulemezHata("Trigonometrik terimin dışında da bilinmeyen var.")
    try:
        P = sp.Poly(g, T)
    except sp.PolynomialError as h:
        raise CozulemezHata("Bu trigonometrik denklemi yazamıyorum.") from h
    if P.degree() not in (1, 2):
        raise CozulemezHata("Bu trigonometrik denklemi yazamıyorum.")
    derece = _derece_mi(L, R, *kosullar)
    if P.degree() == 1:
        v = sp.nsimplify(sp.solve(g, T)[0])
        degerler = [v]
        yol.ekle("Fonksiyonu yalnız bırak", f"{F.__name__} terimini bir tarafta yalnız bırakıyoruz; öbür terimler karşıya geçer, katsayıya bölünür.",
                 sp.Eq(t, v, evaluate=False), kurallar=["MR14", "MR15"])
    else:
        degerler = [sp.nsimplify(r) for r in sp.solve(g, T)]
        yol.ekle("Yeni bilinmeyen", f"{F.__name__}({_duz(u)}) yerine t yazınca ikinci dereceden bir denklem çıkıyor; kökleri t için buluyoruz.",
                 *[p for i, r in enumerate(degerler) for p in (["veya"] if i else []) + [sp.Eq(t, r, evaluate=False)]],
                 esdeger=False)
    a_u, b_u = sp.Poly(u, x).coeff_monomial(x), sp.Poly(u, x).coeff_monomial(1)
    if sp.Poly(u, x).degree() != 1:
        raise CozulemezHata("Açı, bilinmeyenin birinci dereceden bir ifadesi değil.")
    k = sp.Symbol("k", integer=True)
    periyot = sp.pi if F in (sp.tan, sp.cot) else 2 * sp.pi
    aileler = []
    for v in degerler:
        if not v.is_real:
            continue
        if F in (sp.sin, sp.cos) and abs(v) > 1:
            yol.ekle("Değer aralığı", f"{F.__name__} fonksiyonu yalnız −1 ile 1 arasında değer alır; {F.__name__} = {_sayi(v)} olamaz.",
                     sp.Eq(t, v, evaluate=False), esdeger=False)
            continue
        a = _ozel_aci(F, v)
        if a is None:
            raise CozulemezHata("Bu değer bilinen özel açılardan birine karşılık gelmiyor.")
        if F is sp.sin:
            kokler = [a, sp.pi - a] if sp.simplify(sp.pi - a - a) != 0 else [a]
            neden = (f"sin α = {_sayi(v)} olan açılardan biri {_duz(_aci(a, derece))}. Sinüs, birim çemberde y koordinatıdır; "
                     f"aynı y değerini veren ikinci açı {_duz(_aci(sp.pi, derece))} − α'dır. Her tam turda değerler tekrar eder.")
        elif F is sp.cos:
            kokler = [a, -a] if a != 0 and a != sp.pi else [a]
            neden = (f"cos α = {_sayi(v)} olan açılardan biri {_duz(_aci(a, derece))}. Kosinüs, birim çemberde x koordinatıdır; "
                     "aynı x değerini veren ikinci açı −α'dır. Her tam turda değerler tekrar eder.")
        else:
            kokler = [a]
            neden = (f"{F.__name__} α = {_sayi(v)} olan açı {_duz(_aci(a, derece))}. Tanjant ve kotanjant her yarım turda "
                     "tekrar eder; bu yüzden tek bir aile yeter.")
        for kok in kokler:
            aileler.append(kok)
        genel = [sp.Eq(u, _aile(kok, periyot, k, derece), evaluate=False) for kok in kokler]
        yol.ekle("Genel çözüm", neden + " k bir tam sayıdır.",
                 *[p for i, e in enumerate(genel) for p in (["veya"] if i else []) + [e]], ", k ∈ ℤ",
                 kurallar=["MR37"], esdeger=False, ham=True)
    if not aileler:
        yol.ekle("Sonuç", "Hiçbir açı bu değeri vermiyor; denklemin çözümü yok.", "Ç = ∅", esdeger=False)
        yol.genel = False
        return sp.S.EmptySet
    xler = [(kok - b_u) / a_u for kok in aileler]
    adim = abs(periyot / a_u)
    if a_u != 1 or b_u != 0:
        yol.ekle("x'i bul", "Açının içindeki ifadeyi x'e göre çözüyoruz; periyot da x'in katsayısına bölünür.",
                 *[p for i, xv in enumerate(xler) for p in (["veya"] if i else [])
                   + [sp.Eq(x, _aile(xv, adim, k, derece), evaluate=False)]], ", k ∈ ℤ", esdeger=False, ham=True)
    if kosullar:
        A = sp.Intersection(*[_solution_set(c, x) for c in kosullar])
    else:
        A = TRIG_ARALIK
    bulunan = set()
    for xv in xler:
        n0 = int(sp.floor((A.inf - xv) / adim)) - 1 if A.inf.is_finite else -40
        for n in range(n0, n0 + 200):
            deger = sp.nsimplify(xv + n * adim)
            if deger in A:
                bulunan.add(deger)
            elif A.sup.is_finite and deger > A.sup:
                break
    S = sp.FiniteSet(*sorted(bulunan, key=lambda d: float(d)))
    if kosullar:
        liste = ", ".join(f"{x} = {_duz(_aci(d, derece))}" for d in S) or "hiçbiri"
        yol.ekle("Aralıktaki çözümler", f"k'ye sırayla tam sayı değerleri verip istenen aralıkta kalanları seçiyoruz: {liste}.",
                 *_kume_satiri(sp.FiniteSet(*[_aci(d, derece) for d in S]), x), esdeger=False)
        yol.genel = False
    else:
        yol.genel = True
    return S


def _log_dugumleri(f, x):
    from .parse import Log
    return [n for n in sp.preorder_traversal(f) if isinstance(n, (Log, sp.log)) and n.has(x)]


def _log_terimleri(e, x):
    from .parse import Log
    logs, sabit = [], sp.Integer(0)
    for t in sp.Add.make_args(e):
        c, rest = sp.Integer(1), t
        if isinstance(t, sp.Mul):
            sayilar = [a for a in t.args if not a.has(x)]
            digeri = [a for a in t.args if a.has(x)]
            if len(digeri) != 1:
                if not digeri:
                    sabit += t
                    continue
                return None
            c, rest = sp.Mul(*sayilar), digeri[0]
        if isinstance(rest, Log) and rest.has(x):
            if rest.args[1].has(x):
                return None
            logs.append((c, rest.args[0], rest.args[1]))
        elif isinstance(rest, sp.log) and rest.has(x):
            logs.append((c, rest.args[0], sp.E))
        elif not t.has(x):
            sabit += t
        else:
            return None
    return logs, sabit


def _logaritma(yol: Yol, L, R, op, x):
    from .parse import Log
    if op is not sp.Eq:
        raise CozulemezHata("Logaritmalı eşitsizliklerin adımlarını henüz yazamıyorum.")
    sol, sag = _log_terimleri(L, x), _log_terimleri(R, x)
    if sol is None or sag is None:
        raise CozulemezHata("Bu logaritmalı denklemi yazamıyorum.")
    logs = sol[0] + [(-c, a, b) for c, a, b in sag[0]]
    K = sp.nsimplify(sag[1] - sol[1])
    tabanlar = {b for _, _, b in logs}
    if len(tabanlar) != 1 or any(not c.is_Integer for c, _, _ in logs):
        raise CozulemezHata("Logaritmalar aynı tabanda değil.")
    b = tabanlar.pop()
    argumanlar = [a for _, a, _ in logs]
    yol.ekle("Tanım kümesi", "Logaritmanın içi pozitif olmalı. Bulduğumuz değerleri sonda bu koşulla kontrol edeceğiz.",
             *[p for i, a in enumerate(argumanlar) for p in ([" ve "] if i else []) + [sp.Gt(a, 0, evaluate=False)]],
             esdeger=False)
    if len(logs) > 1 or logs[0][0] != 1:
        pay = [a ** c if c != 1 else a for c, a, _ in logs if c > 0]
        payda = [a ** (-c) if c != -1 else a for c, a, _ in logs if c < 0]
        ic = sp.Mul(*pay, evaluate=False) if len(pay) > 1 else (pay[0] if pay else sp.Integer(1))
        if payda:
            ic = sp.Mul(ic, sp.Pow(sp.Mul(*payda, evaluate=False) if len(payda) > 1 else payda[0], -1, evaluate=False),
                        evaluate=False)
        neden = ("Aynı tabanlı logaritmalar toplanırken içleri çarpılır: log(m) + log(n) = log(m·n). Çıkarılırken bölünür. "
                 "Katsayı üs olarak içeri girer: k·log(m) = log(mᵏ). Logaritmanın içindeki toplam ise ayrılmaz.")
        yol.ekle("Logaritmaları birleştir", neden, sp.Eq(Log(ic, b), K, evaluate=False), kurallar=["MR34", "MR35"])
    else:
        ic = logs[0][1]
        if L != Log(ic, b) or R != K:
            yol.ekle("Logaritmayı yalnız bırak", "Logaritmalı terimi bir tarafa, sayıları öbür tarafa topluyoruz.",
                     sp.Eq(Log(ic, b), K, evaluate=False))
    hedef = sp.simplify(sp.Pow(b, K))
    yol.ekle("Tanımı kullan", f"log_b(m) = c demek, b^c = m demektir. Burada b = {_duz(b)}, c = {_duz(K)}.",
             sp.Eq(ic, sp.Pow(b, K, evaluate=False), evaluate=False), esdeger=False)
    yol.ekle("Hesapla", "Kuvveti hesaplıyoruz.", sp.Eq(ic, hedef, evaluate=False))
    aday = _bagint_coz(yol, sp.Eq(ic, hedef, evaluate=False), x, ust=False)
    if not isinstance(aday, sp.FiniteSet):
        aday = sp.Intersection(aday, *[_solution_set(sp.Gt(a, 0), x) for a in argumanlar])
        yol.ekle("Tanım kümesiyle kesiştir", "Logaritmaların içinin pozitif olduğu yerleri alıyoruz.", *_kume_satiri(aday, x),
                 esdeger=False)
        return aday
    kalan = [r for r in aday if all(sp.simplify(a.doit().subs(x, r)) > 0 for a in argumanlar)]
    atilan = [r for r in aday if r not in kalan]
    neden = ("Bulunan " + ", ".join(_sayi(r) for r in atilan) + " bir logaritmanın içini pozitif yapmıyor; atılır." if atilan
             else "Bulunan değerlerde bütün logaritmaların içi pozitif; hepsi geçerli.")
    S = sp.FiniteSet(*kalan)
    yol.ekle("Tanım kümesini kontrol et", neden, *_kume_satiri(S, x), esdeger=False)
    return S


def _zincir_coz(yol: Yol, parcalar, x):
    from .mathml import _zincir
    z = _zincir(sp.And(*parcalar, evaluate=False)) if len(parcalar) == 2 else None
    ters = {"<": sp.Lt, "≤": sp.Le}
    if z:
        a, o1, m, o2, b = z
        try:
            P = sp.Poly(sp.expand(m.doit()), x)
        except sp.PolynomialError:
            P = None
        if P is not None and P.degree() == 1 and not a.has(x) and not b.has(x):
            p, q = P.coeff_monomial(x), P.coeff_monomial(1)
            a, b = a.doit(), b.doit()
            if q != 0:
                yol.ekle("Üç taraftan çıkar", f"Ortadaki sabiti yok etmek için üç taraftan da {_sayi(q)} çıkarıyoruz; "
                         "eşitsizliğin her parçası aynı işlemi görür.",
                         Zincir(sp.nsimplify(a - q), o1, sp.Mul(p, x), o2, sp.nsimplify(b - q)), kurallar=["MR14"],
                         esdeger=False)
            lo, hi = sp.nsimplify((a - q) / p), sp.nsimplify((b - q) / p)
            if p < 0:
                lo, hi, o1, o2 = hi, lo, o2, o1
                neden = f"Üç tarafı {_sayi(p)} sayısına bölüyoruz. Negatif sayıya bölünce iki işaretin de yönü döner."
                kural = ["MR15", "MR17"]
            else:
                neden = f"Üç tarafı {_sayi(p)} sayısına bölüyoruz."
                kural = ["MR15"]
            if p != 1:
                yol.ekle("Katsayıya böl", neden, Zincir(lo, o1, x, o2, hi), kurallar=kural, esdeger=False)
            S = sp.Intersection(_solution_set(ters[o1](lo, x), x), _solution_set(ters[o2](x, hi), x))
            return S
    kumeler = []
    for i, r in enumerate(parcalar, 1):
        yol.ekle(f"{i}. eşitsizlik", "Her eşitsizliği ayrı ayrı çözüyoruz; sonunda ikisini birden sağlayan sayıları alacağız.",
                 r, esdeger=False)
        kumeler.append(_bagint_coz(yol, r, x, ust=False))
    S = sp.Intersection(*kumeler)
    yol.ekle("Kesişim", "İki koşulu birden sağlayan sayılar, iki çözüm kümesinin kesişimidir.", *_kume_satiri(S, x),
             esdeger=False)
    return S


def _sistem_ekle(yol: Yol, cozumler, baslik, neden, *parcalar, kurallar=()):
    from .verify import sistemden_cikar_mi
    yol.ekle(baslik, neden, *parcalar, kurallar=kurallar, esdeger=False)
    a = yol.adimlar[-1]
    for p in parcalar:
        if isinstance(p, sp.Equality):
            ok = sistemden_cikar_mi(cozumler, p)
            if ok is False:
                raise CozulemezHata("Kurduğum yolda bir satır sistemden çıkmıyor; göstermiyorum.")
    a["_on_denetim"] = True


def _sistem(yol: Yol, denklemler):
    from .verify import sistem_cozumu
    syms = sorted(set().union(*[d.free_symbols for d in denklemler]), key=lambda s: s.name)
    if len(denklemler) != 2 or len(syms) != 2:
        raise CozulemezHata("Şimdilik iki bilinmeyenli iki denklemden oluşan sistemlerin adımlarını yazabiliyorum.")
    x, y = syms
    satir = []
    for d in denklemler:
        f = sp.expand(d.lhs.doit() - d.rhs.doit())
        try:
            P = sp.Poly(f, x, y)
        except sp.PolynomialError as h:
            raise CozulemezHata("Sistem doğrusal değil.") from h
        if P.total_degree() != 1:
            raise CozulemezHata("Sistem doğrusal değil; bu türün adımlarını henüz yazamıyorum.")
        satir.append((P.coeff_monomial(x), P.coeff_monomial(y), -P.coeff_monomial(1)))
    cozumler = sistem_cozumu(sp.And(*denklemler, evaluate=False))
    if cozumler is None:
        raise CozulemezHata("Sistemi çözemedim.")

    def denk(a, b, c):
        return sp.Eq(_toplam([sp.Mul(a, x), sp.Mul(b, y)]), c, evaluate=False)
    duzen = [denk(*r) for r in satir]
    if [_duz(d) for d in duzen] != [_duz(d) for d in denklemler]:
        _sistem_ekle(yol, cozumler, "Düzenle", "İki denklemi de bilinmeyenler solda, sayılar sağda olacak biçimde yazıyoruz.",
                     duzen[0], " ; ", duzen[1], kurallar=["MR14"])
    (a1, b1, c1), (a2, b2, c2) = satir
    D = a1 * b2 - a2 * b1
    if D == 0:
        tutarli = a1 * c2 - a2 * c1 == 0 and b1 * c2 - b2 * c1 == 0
        oranlar = [sp.Rational(p, q) if q else None for p, q in ((a1, a2), (b1, b2), (c1, c2))]
        metin = (f"{_sayi(a1)}/{_sayi(a2)} = {_sayi(b1)}/{_sayi(b2)}" +
                 (f" = {_sayi(c1)}/{_sayi(c2)}" if tutarli else f" ≠ {_sayi(c1)}/{_sayi(c2)}"))
        neden = ("x'in, y'nin ve sabitlerin oranı aynı: iki denklem aynı doğruyu anlatıyor. Birini sağlayan her (x, y) "
                 "ötekini de sağlar; sonsuz çözüm var." if tutarli else
                 "x ile y'nin katsayıları aynı oranda ama sabitler değil: iki doğru paralel, hiç kesişmez. Çözüm yok.")
        del oranlar
        yol.ekle("Katsayıları karşılaştır", neden, metin, esdeger=False)
        yol.ekle("Sonuç", "Sistemin " + ("sonsuz çözümü var." if tutarli else "çözümü yok."),
                 "Sonsuz çözüm" if tutarli else "Çözüm yok", esdeger=False)
        yol.sistem_sonuc = None if not tutarli else "sonsuz"
        return cozumler
    birli = [(i, v) for i, (a, b, _) in enumerate(satir) for v, k in ((x, a), (y, b)) if k in (1, -1)]
    if birli:
        i, v = birli[0]
        a, b, c = satir[i]
        u = y if v is x else x
        kv, ku = (a, b) if v is x else (b, a)
        ifade = _sirali(sp.expand((c - ku * u) / kv))
        _sistem_ekle(yol, cozumler, "Yalnız bırak",
                     f"{i + 1}. denklemde {v} kolayca yalnız kalıyor (katsayısı {_sayi(kv)}). Ötekini karşıya atıyoruz.",
                     sp.Eq(v, ifade, evaluate=False), kurallar=["MR14"])
        j = 1 - i
        aj, bj, cj = satir[j]
        kvj, kuj = (aj, bj) if v is x else (bj, aj)
        yerine = sp.Eq(_toplam([sp.Mul(kuj, u), sp.Mul(kvj, ifade, evaluate=False) if kvj not in (1,) else ifade]),
                       cj, evaluate=False)
        _sistem_ekle(yol, cozumler, "Yerine koy",
                     f"Bulduğumuz ifadeyi {j + 1}. denklemde {v} yerine yazıyoruz. Artık tek bilinmeyen var. "
                     "Yerine koyarken parantez kullanırız; katsayı parantezin içindeki her terimle çarpılır.",
                     yerine, kurallar=["MR10"])
        sonuc = _dogrusal(yol, yerine.lhs, yerine.rhs, sp.Eq, u, ad="Tek bilinmeyenli denklem")
        if sonuc[0] != "kok":
            raise CozulemezHata("Sistemin çözümü tek değil.")
        uv = sonuc[2]
        vv = sp.nsimplify(ifade.subs(u, uv))
        with sp.evaluate(False):
            ara = ifade.subs(u, uv)
        _sistem_ekle(yol, cozumler, "Geri koy", f"{u} = {_sayi(uv)} değerini {v} için bulduğumuz ifadede yerine koyuyoruz.",
                     sp.Eq(v, ara, evaluate=False))
        _sistem_ekle(yol, cozumler, "Hesapla", "İşlemi yapıyoruz.", sp.Eq(v, vv, evaluate=False))
        degerler = {u: uv, v: vv}
    else:
        m = sp.ilcm(int(abs(b1)), int(abs(b2))) if b1.is_Integer and b2.is_Integer else None
        if m is None:
            raise CozulemezHata("Katsayılar tam sayı değil.")
        k1, k2 = m // abs(b1), m // abs(b2)
        e1 = (a1 * k1, b1 * k1, c1 * k1)
        e2 = (a2 * k2, b2 * k2, c2 * k2)
        if k1 != 1 or k2 != 1:
            _sistem_ekle(yol, cozumler, "Katsayıları eşitle",
                         f"{y} yok olsun diye birinci denklemi {k1}, ikinciyi {k2} ile çarpıyoruz. "
                         "Bir denklemi çarparken iki tarafındaki her terim çarpılır.",
                         denk(*e1), " ; ", denk(*e2), kurallar=["MR22"])
        topla = e1[1] == -e2[1]
        A, C = (e1[0] + e2[0], e1[2] + e2[2]) if topla else (e1[0] - e2[0], e1[2] - e2[2])
        neden = (f"{y} katsayıları zıt işaretli; denklemleri taraf tarafa topluyoruz." if topla else
                 f"{y} katsayıları aynı; birinci denklemden ikinciyi taraf tarafa çıkarıyoruz. Çıkarırken her terimin işareti değişir.")
        _sistem_ekle(yol, cozumler, "Topla" if topla else "Çıkar", neden, sp.Eq(sp.Mul(A, x), C, evaluate=False),
                     kurallar=[] if topla else ["MR09"])
        xv = sp.nsimplify(C / A)
        if A != 1:
            _sistem_ekle(yol, cozumler, "Katsayıya böl", f"İki tarafı {_sayi(A)} sayısına bölüyoruz.",
                         sp.Eq(x, xv, evaluate=False), kurallar=["MR15"])
        yerine = sp.Eq(_toplam([sp.Mul(a1, xv, evaluate=False) if a1 != 1 else xv, sp.Mul(b1, y)]), c1, evaluate=False)
        _sistem_ekle(yol, cozumler, "Yerine koy", f"{x} = {_sayi(xv)} değerini birinci denklemde yerine koyuyoruz.", yerine)
        sonuc = _dogrusal(yol, yerine.lhs, yerine.rhs, sp.Eq, y, ad="Tek bilinmeyenli denklem")
        degerler = {x: xv, y: sonuc[2]}
    son = [sp.Eq(s, degerler[s], evaluate=False) for s in (x, y)]
    _sistem_ekle(yol, cozumler, "Sonuç", "İki denklemi de sağlayan tek ikili bu. İstersen iki denklemde de yerine koyup kontrol edebilirsin.",
                 son[0], " , ", son[1])
    yol.sistem_sonuc = degerler
    return cozumler


def _ayni_kume(A, B) -> bool:
    if A == B:
        return True
    if isinstance(A, sp.FiniteSet) and isinstance(B, sp.FiniteSet) and len(A) == len(B):
        try:
            a = sorted(complex(sp.N(v)).real for v in A)
            b = sorted(complex(sp.N(v)).real for v in B)
            return all(abs(u - v) < 1e-9 for u, v in zip(a, b))
        except Exception:
            return False
    try:
        return sp.simplify(A - B) is sp.S.EmptySet and sp.simplify(B - A) is sp.S.EmptySet
    except Exception:
        return False


def _denetle(yol: Yol) -> int:
    n = 0
    onceki, grup = None, None
    for a in yol.adimlar:
        nes = a.pop("_nesne", None)
        if a.pop("_on_denetim", None):
            a["denetlendi"] = True
            n += 1
            onceki = None
            continue
        if a["grup"] != grup:
            onceki, grup = None, a["grup"]
        if nes is None or not a["esdeger"]:
            onceki = None if not a["esdeger"] else onceki
            a["denetlendi"] = False
            continue
        if onceki is not None and type(onceki) is not type(nes) and (
                isinstance(onceki, sp.core.relational.Relational) != isinstance(nes, sp.core.relational.Relational)):
            onceki = None
        if onceki is not None:
            try:
                if isinstance(nes, sp.core.relational.Relational):
                    ok = compare_rel(onceki, nes).dogru
                else:
                    ok = compare_expr(onceki, nes).dogru
            except Exception:
                ok = None
            a["denetlendi"] = bool(ok)
            if ok is False:
                raise CozulemezHata("Kurduğum yolda bir adım denetimden geçmedi; göstermiyorum.")
            n += bool(ok)
        else:
            a["denetlendi"] = False
        onceki = nes
    return n


REGRESYON_GUNLUGU = Path(__file__).resolve().parents[2] / "data" / "logs" / "cozum_regresyon.jsonl"


def _regresyon_kaydet(metin: str, mod: str, neden: str, yol: Optional[Yol] = None) -> None:
    try:
        REGRESYON_GUNLUGU.parent.mkdir(parents=True, exist_ok=True)
        with REGRESYON_GUNLUGU.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "soru": metin, "mod": mod, "neden": neden,
                                "son_satir": yol.adimlar[-1]["metin"] if yol and yol.adimlar else None},
                               ensure_ascii=False) + "\n")
    except Exception:
        pass


def _fonksiyon_sorusu(metin: str):
    from . import fonksiyon
    try:
        return fonksiyon.donustur(metin, [])
    except Exception:
        return None


def coz(soru: str, mod: Optional[str] = None, baslangic: str = "") -> Dict:
    metin = baslangic.strip() or soru.strip()
    yol = Yol()
    ilk = "Senin son doğru satırın" if baslangic.strip() else "Soru"
    fs = None if baslangic.strip() else _fonksiyon_sorusu(metin)
    if fs:
        metin, mod = fs["soru"], fs["mod"]
    if mod is None:
        mod = "coz" if re.search(r"(?<![<>!])=|<|>|≤|≥", metin) else "sadelestir"
    try:
        satirlar = parse_line(metin, mod)
    except (ParseError, Exception) as h:
        raise CozulemezHata("Soruyu okuyamadım.") from h
    ln = satirlar[-1]
    if fs:
        yol.ekle("Soru", "Fonksiyonla verilmiş.", soru.strip(), esdeger=False)
        ilk = "Tanımı yerine koy"
    try:
        sonuc = _coz_satir(yol, ln, ilk, fs is not None)
    except CozulemezHata as h:
        if "tutmadı" in str(h) or "denetimden" in str(h) or "sistemden" in str(h):
            _regresyon_kaydet(metin, mod, str(h), yol)
        raise
    except Exception as h:
        _regresyon_kaydet(metin, mod, f"beklenmeyen: {type(h).__name__}: {h}", yol)
        raise CozulemezHata("Bu sorunun adımlarını yazarken bir sorun çıktı; göstermiyorum.") from h
    return dict(sonuc, mod=mod, baslangic=metin)


def _coz_satir(yol: Yol, ln, ilk: str, fonksiyon: bool) -> Dict:
    neden_ilk = ("Fonksiyonun tanımında x gördüğümüz her yere parantez içinde verilen değeri yazıyoruz."
                 if fonksiyon else "Buradan başlıyoruz.")
    if ln.kind == "bilesik" and ln.rel is sp.Or:
        raise CozulemezHata("Bu satır zaten bir sonuç; çözülecek bir soru değil.")
    if ln.kind == "bilesik" and len(ln.as_relation().free_symbols) >= 2:
        if not all(isinstance(p, sp.Equality) for p in ln.parts):
            raise CozulemezHata("Eşitsizlik sistemlerinin adımlarını henüz yazamıyorum.")
        from .mathml import bilesik_mml
        yol.ekle(ilk, neden_ilk, *[q for i, p in enumerate(ln.parts) for q in ([" ; "] if i else []) + [p]], esdeger=False)
        yol.adimlar[-1]["mathml"] = f"<math><mrow>{bilesik_mml(sp.And, ln.parts)}</mrow></math>"
        cozumler = _sistem(yol, list(ln.parts))
        bek = cozumler
        if yol.sistem_sonuc is None:
            dogrulandi = not bek
        elif yol.sistem_sonuc == "sonsuz":
            dogrulandi = bool(bek) and any(v.free_symbols for c in bek for v in c.values())
        else:
            dogrulandi = len(bek) == 1 and all(sp.simplify(bek[0][k] - v) == 0 for k, v in yol.sistem_sonuc.items())
        if not dogrulandi:
            raise CozulemezHata("Kurduğum yolun sonucu bağımsız hesapla tutmadı; göstermiyorum.")
        n = _denetle(yol)
        return {"tur": "sistem", "adimlar": yol.adimlar, "sonuc": yol.adimlar[-1]["metin"], "dogrulandi": True,
                "denetlenen_adim": n}
    if ln.kind in ("rel", "bilesik"):
        if ln.kind == "bilesik" and ln.kume:
            raise CozulemezHata("Bu satır zaten bir çözüm kümesi.")
        R = ln.as_relation()
        x = _degisken(R) if ln.kind == "bilesik" else _degisken(R.lhs, R.rhs)
        if ln.kind == "bilesik":
            from .mathml import bilesik_mml
            yol.ekle(ilk, neden_ilk, *[q for i, p in enumerate(ln.parts) for q in ([" ve "] if i else []) + [p]], esdeger=False)
            yol.adimlar[-1]["mathml"] = f"<math><mrow>{bilesik_mml(sp.And, ln.parts)}</mrow></math>"
            esit = [p for p in ln.parts if isinstance(p, sp.Equality)]
            if len(esit) == 1:
                kosul = [p for p in ln.parts if p is not esit[0]]
                S = _bagint_coz(yol, esit[0], x, kosullar=kosul)
                if not (yol.genel is False and _trig_dugumleri(esit[0], x)):
                    A = sp.Intersection(*[_solution_set(c, x) for c in kosul])
                    S2 = sp.Intersection(S, A)
                    if not _trig_dugumleri(esit[0], x):
                        yol.ekle("Koşulu uygula", "Bulunan değerlerden yalnız verilen koşulu sağlayanlar kalır.",
                                 *_kume_satiri(S2, x), esdeger=False)
                    S = S2
            elif not esit:
                S = _zincir_coz(yol, list(ln.parts), x)
            else:
                raise CozulemezHata("Bu türün adımlarını henüz yazamıyorum.")
        else:
            yol.ekle(ilk, neden_ilk, R)
            S = _bagint_coz(yol, R, x)
        if not yol.genel and not yol.adimlar[-1]["metin"] == " ".join(_duz(p) for p in _kume_satiri(S, x)):
            if _derece_mi(R):
                yol.ekle("Sonuç", "Çözüm kümesi.", *_kume_satiri(sp.FiniteSet(*[_aci(d, True) for d in S])
                                                                if isinstance(S, sp.FiniteSet) else S, x), esdeger=False)
            else:
                yol.ekle("Sonuç", "Çözüm kümesi.", *_kume_satiri(S, x), esdeger=False)
        beklenen = _solution_set(R, x, capraz=True)
        dogrulandi = _ayni_kume(beklenen, S)
        tur = "bağıntı"
    else:
        E = ln.parts[0]
        yol.ekle(ilk, neden_ilk, E)
        son = _ifade_coz(yol, E)
        dogrulandi = compare_expr(E, son).dogru
        tur = "ifade"
    if not dogrulandi:
        raise CozulemezHata("Kurduğum yolun sonucu bağımsız hesapla tutmadı; göstermiyorum.")
    denetlenen = _denetle(yol)
    if len(yol.adimlar) < 2:
        raise CozulemezHata("Bu ifade zaten en sade halinde.")
    return {"tur": tur, "adimlar": yol.adimlar, "sonuc": yol.adimlar[-1]["metin"], "dogrulandi": True,
            "denetlenen_adim": denetlenen}
