from __future__ import annotations

import html
import re
from typing import Union

import sympy as sp
from sympy.printing.mathml import MathMLPresentationPrinter
from sympy.printing.precedence import PRECEDENCE

from .parse import Line, ParseError, parse_line

_TIMES_NUM = re.compile(r"<mo>&InvisibleTimes;</mo>(?=<mn>|<msup><mn>|<mfrac>|<mrow><mn>)")
_DEC = re.compile(r"<mn>(-?\d+)\.(\d+)</mn>")


def _fix(m: str) -> str:
    m = m.replace("<mo><</mo>", "<mo>&lt;</mo>").replace("<mo>></mo>", "<mo>&gt;</mo>")
    m = m.replace("<mo>&lt;=</mo>", "<mo>≤</mo>").replace("<mo>&gt;=</mo>", "<mo>≥</mo>")
    m = m.replace("<mo>-</mo>", "<mo>−</mo>")
    m = re.sub(r"<mn>-(\d)", r"<mo>−</mo><mn>\1", m)
    m = _TIMES_NUM.sub("<mo>·</mo>", m)
    m = _DEC.sub(lambda g: f"<mn>{g.group(1)},{g.group(2).rstrip('0') or '0'}</mn>", m)
    return m


class _Yazici(MathMLPresentationPrinter):
    def _print_Add(self, expr, order=None):
        mrow = self.dom.createElement("mrow")
        for i, t in enumerate(expr.args):
            neg, govde = False, t
            if t.is_Number and t.is_negative:
                neg, govde = True, -t
            elif isinstance(t, sp.Mul) and t.args and t.args[0].is_Number and t.args[0].is_negative:
                neg = True
                rest = list(t.args[1:])
                k = -t.args[0]
                govde = rest[0] if (k == 1 and len(rest) == 1) else sp.Mul(*(([k] if k != 1 else []) + rest), evaluate=False)
            if i or neg:
                mo = self.dom.createElement("mo")
                mo.appendChild(self.dom.createTextNode("-" if neg else "+"))
                mrow.appendChild(mo)
            parantez = isinstance(govde, sp.Add) or (govde.is_Number and govde.is_negative)
            mrow.appendChild(self._paren(govde) if (neg and parantez) else self._print(govde))
        return mrow

    def _print_Pow(self, e, *a, **k):
        if e.exp.is_Number and e.exp.is_negative:
            msup = self.dom.createElement("msup")
            taban = self._print(e.base)
            if not (e.base.is_Symbol or (e.base.is_Integer and e.base >= 0)):
                taban = self._paren(e.base)
            msup.appendChild(taban)
            msup.appendChild(self._print(e.exp))
            return msup
        return super()._print_Pow(e, *a, **k)

    def _print_Mul(self, expr):
        args = list(expr.args)
        nums = [a for a in args if not (isinstance(a, sp.Pow) and a.exp == -1)]
        dens = [a.base for a in args if isinstance(a, sp.Pow) and a.exp == -1]
        if dens and len(nums) > 1 and nums[0] == 1:
            frac = self.dom.createElement("mfrac")
            frac.appendChild(self._part([nums[0]]))
            frac.appendChild(self._part(dens))
            mrow = self.dom.createElement("mrow")
            mrow.appendChild(frac)
            mo = self.dom.createElement("mo")
            mo.appendChild(self.dom.createTextNode("&InvisibleTimes;"))
            mrow.appendChild(mo)
            mrow.appendChild(self._seq(nums[1:]))
            return mrow
        if dens:
            frac = self.dom.createElement("mfrac")
            frac.appendChild(self._part(nums))
            frac.appendChild(self._part(dens))
            return frac
        return self._seq(args)

    def _part(self, fs):
        if not fs:
            return self._print(sp.Integer(1))
        if len(fs) == 1:
            return self._print(fs[0])
        return self._seq(fs)

    def _seq(self, fs):
        mrow = self.dom.createElement("mrow")
        fs = list(fs)
        if fs and fs[0].is_Number and fs[0].is_negative and fs[0] != -1:
            fs = [sp.Integer(-1), -fs[0]] + fs[1:]
        if fs and fs[0] == -1 and len(fs) > 1:
            mo = self.dom.createElement("mo")
            mo.appendChild(self.dom.createTextNode("-"))
            mrow.appendChild(mo)
            fs = fs[1:]
        for i, f in enumerate(fs):
            if i:
                starts_num = f.is_Number or (isinstance(f, sp.Pow) and f.base.is_Number)
                mo = self.dom.createElement("mo")
                mo.appendChild(self.dom.createTextNode("·" if starts_num else "&InvisibleTimes;"))
                mrow.appendChild(mo)
            mrow.appendChild(self.parenthesize(f, PRECEDENCE["Mul"]) if not isinstance(f, sp.Add)
                             else self._paren(f))
        return mrow

    def _mo(self, t):
        mo = self.dom.createElement("mo")
        mo.appendChild(self.dom.createTextNode(t))
        return mo

    def _mi(self, t):
        mi = self.dom.createElement("mi")
        mi.appendChild(self.dom.createTextNode(t))
        return mi

    def _print_Derece(self, e):
        mrow = self.dom.createElement("mrow")
        mrow.appendChild(self._print(e.args[0]) if e.args[0].is_Atom else self._paren(e.args[0]))
        mrow.appendChild(self._mo("°"))
        return mrow

    def _print_Log(self, e):
        a, b = e.args
        mrow = self.dom.createElement("mrow")
        if b == sp.E:
            mrow.appendChild(self._mi("ln"))
        elif b == 10:
            mrow.appendChild(self._mi("log"))
        else:
            msub = self.dom.createElement("msub")
            msub.appendChild(self._mi("log"))
            msub.appendChild(self._print(b))
            mrow.appendChild(msub)
        mrow.appendChild(self._mo("&ApplyFunction;"))
        mrow.appendChild(self._paren(a))
        return mrow

    def _print_And(self, e):
        return self._baglac(e, "ve")

    def _print_Or(self, e):
        return self._baglac(e, "veya")

    def _baglac(self, e, kelime):
        mrow = self.dom.createElement("mrow")
        args = list(e.args)
        zincir = _zincir(e)
        if zincir:
            a, op1, m, op2, b = zincir
            for parca in (a, op1, m, op2, b):
                mrow.appendChild(self._mo(parca) if isinstance(parca, str) else self._print(parca))
            return mrow
        for i, a in enumerate(sorted(args, key=_sira)):
            if i:
                sp_ = self.dom.createElement("mspace")
                sp_.setAttribute("width", "0.5em")
                mrow.appendChild(sp_)
                mt = self.dom.createElement("mtext")
                mt.appendChild(self.dom.createTextNode(kelime))
                mrow.appendChild(mt)
                sp2 = self.dom.createElement("mspace")
                sp2.setAttribute("width", "0.5em")
                mrow.appendChild(sp2)
            mrow.appendChild(self._print(a))
        return mrow

    def _paren(self, f):
        mrow = self.dom.createElement("mrow")
        for t, node in (("(", None), (None, f), (")", None)):
            if t:
                mo = self.dom.createElement("mo")
                mo.appendChild(self.dom.createTextNode(t))
                mrow.appendChild(mo)
            else:
                mrow.appendChild(self._print(node))
        return mrow


_KUCUK = {sp.Lt: "<", sp.Le: "≤", sp.Gt: ">", sp.Ge: "≥"}
_TERS = {sp.Lt: sp.Gt, sp.Le: sp.Ge, sp.Gt: sp.Lt, sp.Ge: sp.Le}


def _sira(r):
    try:
        return float(sp.N(r.rhs)) if isinstance(r, sp.core.relational.Relational) and not r.rhs.free_symbols else 0.0
    except Exception:
        return 0.0


def _zincir(e):
    if not isinstance(e, sp.And) or len(e.args) != 2:
        return None
    r1, r2 = e.args
    if not all(type(r) in _KUCUK for r in (r1, r2)):
        return None

    def kucuk_yonu(r):
        return (r.lhs, type(r), r.rhs) if type(r) in (sp.Lt, sp.Le) else (r.rhs, _TERS[type(r)], r.lhs)
    a1, o1, b1 = kucuk_yonu(r1)
    a2, o2, b2 = kucuk_yonu(r2)
    if b1 == a2:
        return a1, _KUCUK[o1], b1, _KUCUK[o2], b2
    if b2 == a1:
        return a2, _KUCUK[o2], b2, _KUCUK[o1], b1
    return None


def _obj(o) -> str:
    p = _Yazici({"order": "none"})
    return _fix(p.doprint(o).replace("&amp;InvisibleTimes;", "&InvisibleTimes;"))


def bilesik_mml(rel, parts) -> str:
    z = _zincir(rel) if rel is sp.And else None
    if z or not parts:
        return _obj(rel(*parts) if parts else rel)
    sistem = rel is sp.And and all(isinstance(p, sp.Equality) for p in parts)
    ayrac = ('<mo separator="true">;</mo><mspace width="0.8em"/>' if sistem else
             f'<mspace width="0.5em"/><mtext>{"veya" if rel is sp.Or else "ve"}</mtext><mspace width="0.5em"/>')
    return ayrac.join(_obj(p) for p in parts)


def kume_mml(line: Line) -> str:
    from .verify import _solution_set
    rel = line.as_relation()
    syms = sorted(rel.free_symbols, key=str) if isinstance(rel, sp.Basic) else []
    try:
        S = _solution_set(rel, syms[0]) if syms else (sp.S.Reals if rel in (sp.true, sp.S.true) else sp.S.EmptySet)
    except Exception:
        return _obj(rel)
    return "<mi>Ç</mi><mo>=</mo>" + _obj(S)


def line_mml(line: Line) -> str:
    if line.kind == "bilesik" and line.kume:
        body = kume_mml(line)
    elif line.kind == "bilesik" and not line.kume:
        body = bilesik_mml(line.rel, line.parts)
    elif line.kind in ("rel", "bilesik"):
        body = _obj(line.as_relation())
    elif line.kind == "cont":
        body = "<mo>=</mo>" + _obj(line.parts[0])
    else:
        body = _obj(line.parts[0])
    return f"<math><mrow>{body}</mrow></math>"


def expr_mml(e: Union[sp.Basic, str], display: bool = False) -> str:
    if isinstance(e, str):
        return text_mml(e, display)
    d = ' display="block"' if display else ""
    return f"<math{d}>{_obj(e)}</math>"


def text_mml(s: str, display: bool = False) -> str:
    parts = []
    for i, chunk in enumerate(s.split("⇒")):
        if i:
            parts.append('<mspace width="0.6em"/><mo>⇒</mo><mspace width="0.6em"/>')
        for j, piece in enumerate(chunk.split(",")):
            if j:
                parts.append('<mo separator="true">,</mo><mspace width="0.5em"/>')
            piece = piece.strip()
            try:
                ln = parse_line(piece, "coz")[0]
                parts.append(_obj(ln.as_relation() if ln.kind in ("rel", "bilesik") else ln.parts[0]))
            except (ParseError, Exception):
                parts.append(f"<mtext>{html.escape(piece)}</mtext>")
    d = ' display="block"' if display else ""
    return f"<math{d}><mrow>{''.join(parts)}</mrow></math>"
