from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import sympy as sp

from .parse import ParseError, parse_expr_tr

SATIR_RE = re.compile(r"^\s*([A-Za-z])\s*\((.+?)\)\s*=\s*(.*?)\s*$")


def _cagrilar(metin: str, adlar) -> List[Tuple[int, int, str, str]]:
    out, i = [], 0
    while i < len(metin):
        m = re.compile(r"(?<![A-Za-z])([A-Za-z])\s*\(").search(metin, i)
        if not m:
            break
        if m.group(1) not in adlar:
            i = m.end()
            continue
        derin, j = 1, m.end()
        while j < len(metin) and derin:
            derin += {"(": 1, ")": -1}.get(metin[j], 0)
            j += 1
        if derin:
            break
        out.append((m.start(), j, m.group(1), metin[m.end():j - 1]))
        i = j
    return out


def _yaz(e: sp.Expr) -> str:
    return sp.sstr(e, order="none").replace("**", "^")


def _metin_yerine(metin: str, tanim) -> str:
    cag = _cagrilar(metin, tanim)
    for bas, son, ad, arg in reversed(cag):
        v, govde, _ = tanim[ad]
        with sp.evaluate(False):
            konan = govde.xreplace({v: _ifade(_metin_yerine(arg, tanim))})
        metin = metin[:bas] + "(" + _yaz(konan) + ")" + metin[son:]
    return metin


def _denklem_sorusu(tanim, verilen, satirlar) -> Optional[Dict]:
    for ad, arg, sag, ham in verilen:
        if ad not in tanim:
            continue
        try:
            sol = _ifade(_metin_yerine(f"{ad}({arg})", tanim))
            sagi = _ifade(sag)
        except Exception:
            return None
        if len(sol.free_symbols | sagi.free_symbols) != 1:
            continue
        yeni = []
        for s in satirlar:
            try:
                yeni.append(_metin_yerine(s, tanim))
            except Exception:
                yeni.append(s)
        return {"soru": f"{_yaz(sol)} = {_yaz(sagi)}", "mod": "coz", "satirlar": yeni,
                "donusen": [bool(_cagrilar(s, tanim)) for s in satirlar], "notlar": [], "hedef_metin": f"{ad}({arg}) = {sag}"}
    return None


def _ifade(metin: str):
    return parse_expr_tr(metin.replace("?", "").strip())


SORU_EKI = re.compile(r"\s*(?:değeri\s+)?(?:kaçtır|nedir|kaç olur|bulunuz|hesaplayınız|hesaplayın|=\s*\?)\s*\??\s*$",
                      re.IGNORECASE)
AYIRAC = re.compile(r"[\n;]|,(?=\s*[A-Za-z]\s*\()|\s+ise\s+|\s+olduğuna göre\s+|,\s*(?=[a-z]\s*(?:=\s*\?|kaçtır|$))",
                    re.IGNORECASE)


def _parcala(soru: str) -> List[str]:
    out = []
    for p in AYIRAC.split(soru):
        if not p or not p.strip():
            continue
        p = p.strip()
        soru_mu = bool(SORU_EKI.search(p)) or p.endswith("?")
        p = SORU_EKI.sub("", p).rstrip("?").strip()
        if not p:
            continue
        if re.fullmatch(r"[A-Za-z]\s*\(.+\)", p) or (soru_mu and "=" not in p):
            p += " = ?"
        out.append(p)
    return out


def donustur(soru: str, satirlar: List[str]) -> Optional[Dict]:
    parcalar = _parcala(soru)
    tanim: Dict[str, Tuple[sp.Symbol, sp.Expr, str]] = {}
    verilen, hedef = [], None
    for p in parcalar:
        m = SATIR_RE.match(p)
        if not m:
            continue
        ad, arg, sag = m.group(1), m.group(2).strip(), m.group(3)
        if sag in ("?", "", "..."):
            hedef = (ad, arg)
        elif re.fullmatch(r"[a-z]", arg) and ad not in tanim:
            try:
                tanim[ad] = (_ifade(arg), _ifade(sag), p.strip())
            except ParseError:
                return None
        else:
            verilen.append((ad, arg, sag, p.strip()))
    if not tanim:
        return None
    if hedef is None or hedef[0] not in tanim:
        return _denklem_sorusu(tanim, verilen, satirlar)

    def yerine(metin: str) -> sp.Expr:
        cag = _cagrilar(metin, tanim)
        for bas, son, ad, arg in reversed(cag):
            v, govde, _ = tanim[ad]
            with sp.evaluate(False):
                konan = govde.xreplace({v: yerine(arg)})
            metin = metin[:bas] + "(" + _yaz(konan) + ")" + metin[son:]
        return _ifade(metin)

    notlar, kosul = [], {}
    for ad, arg, sag, ham in verilen:
        if ad not in tanim:
            continue
        try:
            fark = sp.simplify(yerine(f"{ad}({arg})") - _ifade(sag))
        except Exception:
            continue
        if fark == 0:
            continue
        if not fark.free_symbols:
            beklenen = sp.expand(yerine(f"{ad}({arg})"))
            notlar.append(f"Sorudaki “{ham}” bilgisi “{tanim[ad][2]}” tanımıyla çelişiyor: "
                          f"tanıma göre {ad}({arg}) = {_yaz(beklenen)}. "
                          "Denetimde tanım esas alındı.")
            continue
        for v in sorted(fark.free_symbols, key=lambda s: s.name, reverse=True):
            if sp.degree(fark, v) == 1:
                kosul[v] = sp.solve(fark, v)[0]
                notlar.append(f"Sorudaki “{ham}” bilgisi değişkenler arasında bir koşul veriyor; "
                              "denetim bu koşulu hesaba katıyor.")
                break

    def son(e: sp.Expr) -> str:
        return _yaz(e.subs(kosul) if kosul else e)

    try:
        hedef_ifade = yerine(f"{hedef[0]}({hedef[1]})")
    except ParseError:
        return None
    yeni, donusen = [], []
    for s in satirlar:
        m = SATIR_RE.match(s)
        govde = m.group(3) if m and m.group(1) in tanim else s
        if govde.strip().startswith("="):
            govde = govde.strip()[1:]
        try:
            parcalar_ = [son(yerine(q)) for p in re.split(r"\s*(?:=>|⇒|⟹|→)\s*", govde)
                         for q in p.split("=") if q.strip()]
        except (ParseError, Exception):
            yeni.append(s)
            donusen.append(False)
            continue
        yeni.append("= " + " = ".join(parcalar_))
        donusen.append(bool(m and m.group(1) in tanim) or bool(_cagrilar(s, tanim)))
    return {"soru": son(hedef_ifade), "mod": "sadelestir", "satirlar": yeni, "donusen": donusen,
            "notlar": notlar, "hedef_metin": f"{hedef[0]}({hedef[1]})"}
