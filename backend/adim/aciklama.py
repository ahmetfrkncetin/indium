from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import sympy as sp

from . import guard
from .mathml import expr_mml, line_mml
from .verify import compare_expr, compare_rel, counterexample_expr

ENGELLI = "Bu kısım cevabı açık edeceği için gösterilmiyor."


def _ic(mml: str) -> str:
    return re.sub(r"^<math[^>]*>|</math>$", "", mml.strip())


def _formul(*parcalar) -> str:
    govde = ""
    for p in parcalar:
        if isinstance(p, str):
            govde += f"<mo>{p}</mo>"
        else:
            govde += _ic(expr_mml(p, False))
    return f"<math><mrow>{govde}</mrow></math>"


def _sirala(e):
    if not isinstance(e, sp.Add):
        return e
    def anahtar(t):
        try:
            d = sp.Poly(t, *sorted(e.free_symbols, key=str)).total_degree() if e.free_symbols else 0
        except Exception:
            d = 0
        return (-d, 0 if not t.is_Number else 1)
    return sp.Add(*sorted(e.args, key=anahtar), evaluate=False)


class Cumle:
    def __init__(self):
        self.parcalar: List[Dict] = []
        self.duz = ""

    def t(self, metin: str) -> "Cumle":
        self.parcalar.append({"t": metin})
        self.duz += metin
        return self

    def m(self, e) -> "Cumle":
        self.parcalar.append({"m": _formul(e)})
        self.duz += f"${_duz(e)}$"
        return self


def _duz(e) -> str:
    return str(e).replace("**", "^")


def _sayi(v) -> str:
    try:
        v = sp.nsimplify(v)
    except Exception:
        pass
    s = str(v)
    if isinstance(v, sp.Float) or (hasattr(v, "is_Rational") and v.is_Rational and not v.is_Integer):
        s = str(sp.N(v, 4)).rstrip("0").rstrip(".") if isinstance(v, sp.Float) else s
    return s.replace("-", "−").replace(".", ",")


def fark(a, b) -> Optional[Tuple]:
    if a == b:
        return None
    if (type(a) is type(b) and getattr(a, "args", None) and len(a.args) == len(b.args)
            and not a.is_Atom and isinstance(a, (sp.Add, sp.Mul, sp.Pow, sp.Rel))):
        farkli = [(x, y) for x, y in zip(a.args, b.args) if x != y]
        if len(farkli) == 1:
            return fark(*farkli[0])
    return (a, b)


def _ayni_tabanli_us_topla(e):
    pows = [f for f in e.args if isinstance(f, sp.Pow)]
    if len(pows) == len(e.args) and len({p.base for p in pows}) == 1:
        return sp.Pow(pows[0].base, sp.Add(*[p.exp for p in pows], evaluate=False), evaluate=False)
    return None


def _dogru_bicim(kural_id: str, eski):
    try:
        if kural_id in ("MR01", "MR09", "MR10", "MR13"):
            return sp.expand(eski)
        if kural_id == "MR12":
            return sp.together(eski)
        if kural_id == "MR03" and isinstance(eski, sp.Mul):
            return _ayni_tabanli_us_topla(eski)
        if kural_id == "MR04" and isinstance(eski, sp.Pow) and isinstance(eski.base, sp.Pow):
            return sp.Pow(eski.base.base, sp.Mul(eski.base.exp, eski.exp, evaluate=False), evaluate=False)
        if kural_id == "MR05" and isinstance(eski, sp.Pow) and isinstance(eski.base, sp.Mul):
            return sp.Mul(*[sp.Pow(f, eski.exp, evaluate=False) for f in eski.base.args], evaluate=False)
        if kural_id == "MR06" and isinstance(eski, sp.Pow) and eski.exp.is_negative:
            return sp.Mul(1, sp.Pow(sp.Pow(eski.base, -eski.exp, evaluate=False), -1, evaluate=False),
                          evaluate=False)
        if kural_id == "MR07" and isinstance(eski, sp.Pow) and eski.exp.is_Integer and 1 < eski.exp <= 6:
            return sp.Mul(*([eski.base] * int(eski.exp)), evaluate=False)
        if kural_id == "MR08" and isinstance(eski, sp.Pow) and eski.exp == 0:
            return sp.Integer(1)
    except Exception:
        return None
    return None


def _dogru_tasima(r_old, r_new):
    for kalan_sol in (True, False):
        eski_taraf, eski_karsi = (r_old.lhs, r_old.rhs) if kalan_sol else (r_old.rhs, r_old.lhs)
        yeni_taraf = r_new.lhs if kalan_sol else r_new.rhs
        t = sp.simplify(eski_taraf - yeni_taraf)
        if t == 0:
            continue
        karsi = sp.Add(eski_karsi, -t, evaluate=False)
        aday = r_old.func(yeni_taraf, karsi, evaluate=False) if kalan_sol else \
            r_old.func(karsi, yeni_taraf, evaluate=False)
        try:
            if compare_rel(r_old, aday).dogru:
                return aday
        except Exception:
            continue
    return None


def _ogrenci_parcasi(onceki, yeni, aday, kural_parcasi):
    try:
        if yeni.kind == "rel":
            ra, ry = aday, yeni.as_relation()
            taraf = 0 if ra.lhs != onceki.as_relation().lhs else 1
            a_side, y_side = (ra.lhs, ry.lhs) if taraf == 0 else (ra.rhs, ry.rhs)
        else:
            a_side, y_side = aday, yeni.parts[0]
        if not kural_parcasi.free_symbols:
            return kural_parcasi if isinstance(kural_parcasi, sp.Pow) else sp.nsimplify(kural_parcasi)
        o = sp.expand(y_side - (a_side - kural_parcasi))
        if compare_expr(o, kural_parcasi).dogru:
            return _sirala(o)
    except Exception:
        pass
    return kural_parcasi


def acikla(fe, eslesmeler, no: int, hedef, mod: str, dil: str = "tr") -> List[Dict]:
    from .dil import kural_adi, sayi as dsayi, t as T
    S = lambda v: dsayi(_sayi(v), dil)
    onceki, yeni = fe.onceki, fe.yeni
    avoid = list(hedef.cozum) if (hedef is not None and isinstance(getattr(hedef, "cozum", None), sp.FiniteSet)) else []
    adimlar: List[Dict] = []

    if no <= 1:
        adimlar.append({"baslik": T("b_nereye", dil), "metin": T("ilk_adim", dil)})
    else:
        adimlar.append({"baslik": T("b_nereye", dil), "metin": T("ilk_n", dil, n=no - 1, m=no)})

    es = eslesmeler[0] if eslesmeler else None
    eski_alt = yeni_alt = None
    if es is not None and es.kural.seviye == "ifade" and onceki.kind != "bilesik":
        f = fark(onceki.as_relation() if onceki.kind == "rel" else onceki.parts[0], es.aday)
        if f:
            eski_alt, yeni_alt = f
    if eski_alt is not None:
        yeni_alt = _ogrenci_parcasi(onceki, yeni, es.aday, yeni_alt)
    if eski_alt is not None:
        adimlar.append({"baslik": T("b_degisti", dil), "metin": T("parca", dil),
                        "formuller": [{"etiket": T("sen_yazdin", dil), "mathml": _formul(eski_alt, "→", yeni_alt)}]})
    else:
        adimlar.append({"baslik": T("b_degisti", dil), "metin": T("gecis", dil),
                        "formuller": [{"etiket": T("once", dil), "mathml": line_mml(onceki)},
                                      {"etiket": T("sonra", dil), "mathml": line_mml(yeni)}]})

    neden = None
    if eski_alt is not None and isinstance(eski_alt, sp.Expr) and eski_alt.free_symbols:
        ce = counterexample_expr(eski_alt, yeni_alt, avoid=avoid)
        if ce:
            deg = ", ".join(f"{k} = {_sayi(v)}" for k, v in ce["degerler"].items())
            deg = dsayi(deg, dil) if dil == "ar" else deg
            neden = (Cumle().t(T("koyalim", dil, deg=deg)).m(eski_alt).t(T("veriyor", dil, a=S(ce["sol"])))
                     .m(yeni_alt).t(T("ise", dil, b=S(ce["sag"]))))
    elif eski_alt is not None and not eski_alt.free_symbols:
        try:
            a, b = sp.N(eski_alt), sp.N(yeni_alt)
            neden = (Cumle().m(eski_alt).t(T("hesaplaninca", dil, a=S(a))).m(yeni_alt)
                     .t(T("esit_degil", dil, b=S(b))))
        except Exception:
            neden = None
    if neden is None:
        from .servis import karsi_ornek_sec
        ce = karsi_ornek_sec(fe, hedef)
        if ce and dil == "tr":
            neden = Cumle().t(ce["metin"])
        elif ce and ce.get("saglayan"):
            deg = ", ".join(f"{k} = {dsayi(v, dil)}" for k, v in ce["degerler"].items())
            neden = Cumle().t(T("saglar_" + ce["saglayan"], dil, deg=deg))
        elif ce and ce.get("degerler") and ce.get("onceki") is not None:
            deg = ", ".join(f"{k} = {dsayi(v, dil)}" for k, v in ce["degerler"].items())
            neden = Cumle().t(T("genel_ce", dil, deg=deg, a=dsayi(str(ce.get("onceki")), dil),
                                b=dsayi(str(ce.get("yeni")), dil)))
        else:
            neden = Cumle().t(T("genel", dil))
    adimlar.append({"baslik": T("b_neden", dil), "metin": neden})

    if es is not None and es.eslik is not None:
        from .curriculum import KAZANIMLAR
        from .mathml import text_mml
        formuller = []
        for k in (es.kural, es.eslik):
            formuller += [{"etiket": T("yanlis", dil), "mathml": text_mml(k.kalip, False), "tur": "yanlis"},
                          {"etiket": T("dogru", dil), "mathml": text_mml(k.dogrusu, False), "tur": "dogru"}]
        adimlar.append({"baslik": T("b_kural", dil),
                        "metin": T("yanilgi_cift", dil, a=kural_adi(es.kural.id, es.kural.ad, dil),
                                   b=kural_adi(es.eslik.id, es.eslik.ad, dil)),
                        "formuller": formuller,
                        "kazanim": "; ".join(f"{k.kazanim}: {KAZANIMLAR[k.kazanim]['baslik']}"
                                             for k in (es.kural, es.eslik))})
    elif es is not None:
        from .curriculum import KAZANIMLAR
        from .mathml import text_mml
        adimlar.append({"baslik": T("b_kural", dil),
                        "metin": T("yanilgi", dil, ad=kural_adi(es.kural.id, es.kural.ad, dil)),
                        "formuller": [{"etiket": T("yanlis", dil), "mathml": text_mml(es.kural.kalip, False), "tur": "yanlis"},
                                      {"etiket": T("dogru", dil), "mathml": text_mml(es.kural.dogrusu, False), "tur": "dogru"}],
                        "kazanim": f"{es.kural.kazanim}: {KAZANIMLAR[es.kural.kazanim]['baslik']}"})
    else:
        from .malrules import KUTUPHANE
        adimlar.append({"baslik": T("b_kural", dil), "metin": T("kural_yok", dil, n=len(KUTUPHANE))})

    dogru = None
    if es is not None and es.eslik is not None:
        pass
    elif es is not None and eski_alt is not None:
        aday = _dogru_bicim(es.kural.id, eski_alt)
        if aday is not None and compare_expr(eski_alt, aday).dogru and aday != eski_alt:
            dogru = ("ifade", eski_alt, _sirala(aday))
    elif es is not None and es.kural.id == "MR14" and onceki.kind == "rel" and yeni.kind == "rel":
        aday = _dogru_tasima(onceki.as_relation(), yeni.as_relation())
        if aday is not None:
            dogru = ("baginti", None, aday)
    if dogru is not None:
        tur, e, d = dogru
        if tur == "ifade":
            metin = Cumle().m(e).t(T("dogru_hali", dil) + T("sayi_koy" if e.free_symbols else "hesapla", dil))
            mml = _formul(e, "=", d)
            kontrol = f"${_duz(e)} = {_duz(d)}$"
        else:
            metin = T("tasima", dil, no=no)
            mml = _formul(d.lhs, {sp.Eq: "=", sp.Lt: "<", sp.Gt: ">", sp.Le: "≤", sp.Ge: "≥"}.get(d.func, "="), d.rhs)
            kontrol = f"${_duz(d.lhs)} = {_duz(d.rhs)}$"
        adim = {"baslik": T("b_dogrusu", dil), "metin": metin,
                "formuller": [{"etiket": T("dogru", dil), "mathml": mml, "tur": "dogru"}],
                "gizli": True, "_kontrol": kontrol}
        adimlar.append(adim)

    adimlar.append({"baslik": T("b_sira", dil), "metin": T("sira", dil, no=no)})

    out = []
    for a in adimlar:
        if isinstance(a["metin"], Cumle):
            a["parcalar"], a["metin"] = a["metin"].parcalar, a["metin"].duz
        kontrol = a.pop("_kontrol", None)
        if hedef is not None:
            for parca in filter(None, (a["metin"], kontrol)):
                d = guard.denetle(parca, hedef)
                if not d.gecti:
                    a = {"baslik": a["baslik"], "metin": T("engelli", dil), "engellendi": d.nedenler}
                    break
        out.append(a)
    return out
