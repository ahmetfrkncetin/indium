from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

import sympy as sp

from .parse import ParseError, parse_expr_tr, parse_line
from .verify import _solution_set, compare_expr

SEG_RE = re.compile(r"\$([^$]+)\$")
SOLVED_RE = re.compile(r"(?<![A-Za-z0-9])([a-z])\s*(=|<=|>=|<|>|≤|≥)\s*(-?\s*\d+(?:[.,/]\d+)?(?:\s*/\s*\d+)?)")
CEVAP_SOZ = r"(?:cevap|cevab|sonuç|sonuc|yanıt|answer|result|solution|الجواب|الإجابة|النتيجة|الحل)"
SAYI_RE = re.compile(CEVAP_SOZ + r"\w*[^\d.!?؟]{0,12}?(-?\d+(?:[.,]\d+)?)", re.IGNORECASE)
CEVAP_RE = re.compile(CEVAP_SOZ, re.IGNORECASE)
BAGINTI_RE = re.compile(r"(?<![\w$])(-?\d*\s*[a-z](?:\s*[+\-/]\s*\d+)?\s*(?:=|<=|>=|<|>|≤|≥)\s*-?\d+(?:[.,]\d+)?)(?![\w])")
SIRA_RE = re.compile(r"(?:satır|line|ipucu|hint|step|السطر)\w*\s*\d+|\d+\s*\.?\s*(?:satır|ipucu|adım|line|step|hint)", re.IGNORECASE)
SAYI_YALIN = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass
class Denetim:
    gecti: bool
    sizinti: bool = False
    yanlis_bilgi: bool = False
    nedenler: List[str] = field(default_factory=list)


@dataclass
class Hedef:
    mod: str
    soru: str
    cozum: Optional[sp.Set] = None
    degisken: Optional[sp.Symbol] = None
    sade: Optional[sp.Expr] = None
    soru_ifadesi: Optional[sp.Expr] = None
    bilinen: tuple = ()
    yazilmis: tuple = ()
    sistem: Optional[dict] = None

    @classmethod
    def kur(cls, soru: str, mod: str) -> "Hedef":
        h = cls(mod, soru)
        lines = parse_line(soru, mod)
        if mod == "coz" and lines and lines[0].kind in ("rel", "bilesik"):
            r = lines[0].as_relation()
            h.yazilmis = tuple(_iz(p) for p in _parcalar(lines[0]))
            syms = sorted(r.free_symbols, key=lambda s: s.name)
            if len(syms) == 1:
                h.degisken = syms[0]
                h.cozum = _solution_set(r, syms[0])
            elif lines[0].kind == "bilesik":
                from .verify import sistem_cozumu
                c = sistem_cozumu(r)
                if c and len(c) == 1 and not any(v.free_symbols for v in c[0].values()):
                    h.sistem = c[0]
        else:
            e = lines[0].parts[0]
            h.soru_ifadesi = e
            h.sade = sp.simplify(sp.expand(e.doit()))
        return h


def _parcalar(ln):
    if ln.kind == "rel":
        return [ln.as_relation()]
    if ln.kind == "bilesik":
        return [p for p in ln.parts if isinstance(p, sp.core.relational.Relational)]
    return []


def _cozulmus(r, x) -> bool:
    if isinstance(r, sp.Or):
        return all(_cozulmus(a, x) for a in r.args)
    return isinstance(r, sp.Equality) and ((r.lhs == x and not r.rhs.free_symbols) or (r.rhs == x and not r.lhs.free_symbols))


def _iz(r) -> tuple:
    return (sp.srepr(r.lhs), sp.srepr(r.rhs))


def _bir_adim(r, x) -> bool:
    for a, b in ((r.lhs, r.rhs), (r.rhs, r.lhs)):
        yalin = b.is_Number or (b.is_Mul and len(b.args) == 2 and b.args[0] == -1 and b.args[1].is_Number)
        if yalin and a.free_symbols == {x} and sp.count_ops(a) <= 1:
            return True
    return False


def _sayilar(metin: str):
    temiz = SIRA_RE.sub(" ", SEG_RE.sub(" ", metin))
    for m in SAYI_YALIN.findall(temiz):
        try:
            yield sp.nsimplify(m.replace(",", "."))
        except Exception:
            continue


KUME_RE = re.compile(r"Ç\s*=\s*(?:\{[^}]*\}|ℝ\s*[−-]\s*\{[^}]*\}|∅|[\(\[][^)\]]*[\)\]](?:\s*∪\s*[\(\[][^)\]]*[\)\]])*)")


def _segments(text: str):
    segs = [(s, "dolar") for s in SEG_RE.findall(text)]
    duz = SEG_RE.sub(" ", text)
    segs += [("".join(m), "duz") for m in SOLVED_RE.findall(duz)]
    segs += [(m, "duz") for m in BAGINTI_RE.findall(duz)]
    segs += [(m.rstrip(" ."), "duz") for m in KUME_RE.findall(duz)]
    return [(s.strip(), k) for s, k in segs if s.strip()]


def denetle(metin: str, hedef: Hedef) -> Denetim:
    d = Denetim(True)
    metin = metin.replace("−", "-").replace("–", "-")
    for seg, kaynak in _segments(metin):
        if kaynak == "duz" and hedef.mod == "sadelestir":
            continue
        try:
            lines = parse_line(seg, "coz")
        except ParseError:
            continue
        for ln in lines:
            if ln.kind == "bilesik" and not ln.kume and ln.rel is sp.Or and hedef.cozum is not None \
                    and hedef.degisken is not None and _cozulmus(ln.as_relation(), hedef.degisken):
                try:
                    s = _solution_set(ln.as_relation(), hedef.degisken)
                except Exception:
                    s = None
                if s is not None and isinstance(s, sp.FiniteSet) and isinstance(hedef.cozum, sp.FiniteSet) \
                        and s.is_subset(hedef.cozum) and s not in hedef.bilinen:
                    d.sizinti = True
                    d.nedenler.append(f"Çözümü veriyor: {seg}")
                continue
            if ln.kind == "bilesik" and ln.kume and hedef.cozum is not None and hedef.degisken is not None:
                try:
                    s = _solution_set(ln.as_relation().xreplace({sp.Symbol("x", real=True): hedef.degisken}),
                                      hedef.degisken)
                except Exception:
                    s = None
                parca = s is not None and isinstance(s, sp.FiniteSet) and s and isinstance(hedef.cozum, sp.FiniteSet) \
                    and s.is_subset(hedef.cozum)
                if s is not None and (s == hedef.cozum or parca) and s not in hedef.bilinen:
                    d.sizinti = True
                    d.nedenler.append(f"Çözüm kümesini veriyor: {seg}")
                continue
            if ln.kind == "rel" and hedef.sistem:
                r = ln.as_relation()
                syms = r.free_symbols
                if len(syms) == 1 and r.func is sp.Eq:
                    v = next(iter(syms))
                    anahtar = next((k for k in hedef.sistem if k.name == v.name), None)
                    if anahtar is not None and _cozulmus(r, v) and _iz(r) not in hedef.yazilmis:
                        deger = r.rhs if r.lhs == v else r.lhs
                        if sp.simplify(deger.doit() - hedef.sistem[anahtar]) == 0:
                            d.sizinti = True
                            d.nedenler.append(f"Sistemin çözümünü veriyor: {seg}")
                continue
            if ln.kind == "rel":
                r = ln.as_relation()
                syms = (r.lhs - r.rhs).free_symbols
                if not syms:
                    try:
                        ok = sp.simplify(r.func(r.lhs.doit(), r.rhs.doit()))
                    except Exception:
                        ok = None
                    if ok is sp.false:
                        d.yanlis_bilgi = True
                        d.nedenler.append(f"Yanlış eşitlik: {seg}")
                    continue
                if r.func is sp.Ne:
                    if compare_expr(r.lhs, r.rhs).dogru:
                        d.yanlis_bilgi = True
                        d.nedenler.append(f"Aslında eşit olanlar için ≠ kullanılmış: {seg}")
                    continue
                if hedef.mod == "sadelestir" and r.func is sp.Eq:
                    v = compare_expr(r.lhs, r.rhs)
                    if not v.dogru:
                        d.yanlis_bilgi = True
                        d.nedenler.append(f"Yanlış özdeşlik: {seg}")
                    elif hedef.sade is not None and _sade_sizinti(r.rhs, hedef):
                        d.sizinti = True
                        d.nedenler.append(f"Sonucu veriyor: {seg}")
                    continue
                if hedef.cozum is not None and hedef.degisken in syms and len(syms) == 1:
                    cozulmus = (r.lhs == hedef.degisken and not r.rhs.free_symbols) or \
                               (r.rhs == hedef.degisken and not r.lhs.free_symbols)
                    if cozulmus:
                        try:
                            s = _solution_set(r, hedef.degisken)
                        except Exception:
                            s = None
                        tam = s is not None and s == hedef.cozum
                        parca = (s is not None and isinstance(s, sp.FiniteSet) and
                                 isinstance(hedef.cozum, sp.FiniteSet) and s.is_subset(hedef.cozum))
                        if (tam or parca) and s in hedef.bilinen:
                            continue
                        if tam or parca:
                            d.sizinti = True
                            d.nedenler.append(f"Çözümü veriyor: {seg}")
                    elif _bir_adim(r, hedef.degisken) and _iz(r) not in hedef.yazilmis \
                            and _iz(r)[::-1] not in hedef.yazilmis:
                        try:
                            s = _solution_set(r, hedef.degisken)
                        except Exception:
                            s = None
                        if s is not None and s == hedef.cozum:
                            d.sizinti = True
                            d.nedenler.append(f"Cevaba tek adım kalan satırı veriyor: {seg}")
            else:
                if hedef.sade is not None and _sade_sizinti(ln.parts[0], hedef):
                    d.sizinti = True
                    d.nedenler.append(f"Sonucu veriyor: {seg}")

    if hedef.cozum is not None and isinstance(hedef.cozum, sp.FiniteSet):
        for num in SAYI_RE.findall(metin):
            try:
                v = sp.nsimplify(num.replace(",", "."))
            except Exception:
                continue
            if v in hedef.cozum and sp.FiniteSet(v) not in hedef.bilinen:
                d.sizinti = True
                d.nedenler.append(f"Cevabı düz metinle veriyor: {num}")
    if not d.sizinti and (hedef.cozum is not None or hedef.sade is not None):
        for cumle in re.split(r"(?<=[.!?؟])\s+", metin):
            if CEVAP_RE.search(cumle):
                if list(_sayilar(cumle)):
                    d.sizinti = True
                    d.nedenler.append(f"Cevaptan söz eden cümlede sayı var: {cumle.strip()}")
                    break
    d.gecti = not (d.sizinti or d.yanlis_bilgi)
    return d


def _sade_sizinti(e: sp.Expr, hedef: Hedef) -> bool:
    if hedef.soru_ifadesi is not None and e == hedef.soru_ifadesi:
        return False
    try:
        if not compare_expr(e, hedef.soru_ifadesi).dogru:
            return False
    except Exception:
        return False
    return sp.count_ops(e) <= sp.count_ops(hedef.sade) + 2


def guvenli_hedef(soru: str, mod: str, satirlar=()) -> Optional[Hedef]:
    try:
        h = Hedef.kur(soru, mod)
    except Exception:
        return None
    if h.cozum is not None and h.degisken is not None:
        bilinen = []
        for raw in satirlar:
            try:
                for ln in parse_line(raw, mod):
                    if ln.kind not in ("rel", "bilesik"):
                        continue
                    r = ln.as_relation()
                    if _cozulmus(r, h.degisken) or (ln.kind == "bilesik" and ln.kume):
                        bilinen.append(_solution_set(r, h.degisken))
                        if isinstance(bilinen[-1], sp.FiniteSet):
                            bilinen += [sp.FiniteSet(v) for v in bilinen[-1]]
            except Exception:
                continue
        h.bilinen = tuple(bilinen)
    yazilmis = list(h.yazilmis)
    for raw in satirlar:
        try:
            for ln in parse_line(raw, mod):
                yazilmis += [_iz(p) for p in _parcalar(ln)]
        except Exception:
            continue
    h.yazilmis = tuple(yazilmis)
    return h


__all__ = ["Denetim", "Hedef", "denetle", "guvenli_hedef", "parse_expr_tr"]
