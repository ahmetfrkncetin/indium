from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Union

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)


class Derece(sp.Function):
    nargs = 1

    def doit(self, deep=True, **hints):
        a = self.args[0].doit(deep=deep, **hints) if deep else self.args[0]
        return a * sp.pi / 180

    def _eval_evalf(self, prec):
        return (self.args[0] * sp.pi / 180)._eval_evalf(prec)

    def _eval_is_real(self):
        return self.args[0].is_real

    def _sympystr(self, printer):
        return f"{printer._print(self.args[0])}°"


class Log(sp.Function):
    nargs = 2

    def doit(self, deep=True, **hints):
        a, b = (t.doit(deep=deep, **hints) for t in self.args) if deep else self.args
        return sp.log(a) if b == sp.E else sp.log(a, b)

    def _eval_evalf(self, prec):
        a, b = self.args
        return (sp.log(a) / sp.log(b))._eval_evalf(prec)

    def _sympystr(self, printer):
        a, b = self.args
        if b == sp.E:
            return f"ln({printer._print(a)})"
        return f"log_{printer._print(b)}({printer._print(a)})"


def loglari_topla(v: sp.Basic) -> sp.Basic:
    def uygun(e):
        return isinstance(e, sp.Mul) and any(isinstance(f, sp.Pow) and f.exp == -1 and isinstance(f.base, sp.log)
                                             for f in e.args)

    def cevir(e):
        payda = [f for f in e.args if isinstance(f, sp.Pow) and f.exp == -1 and isinstance(f.base, sp.log)][0]
        b = payda.base.args[0]
        pay = [f for f in e.args if f is not payda]
        loglar = [f for f in pay if isinstance(f, sp.log)]
        if len(loglar) != 1:
            return e
        diger = [f for f in pay if f is not loglar[0]]
        return sp.Mul(*diger, Log(loglar[0].args[0], b), evaluate=False) if diger else Log(loglar[0].args[0], b)

    return v.replace(uygun, cevir) if isinstance(v, sp.Basic) else v


def _ln(a, **kw):
    return Log(a, sp.E, **kw)

SYMBOLS = {c: sp.Symbol(c, real=True) for c in "abcdefghkmnpqrstuvwxyz"}
LOCALS = dict(SYMBOLS)
LOCALS.update({"sqrt": sp.sqrt, "kok": sp.sqrt, "pi": sp.pi, "E": sp.E, "der": Derece, "LOG": Log, "ln": _ln,
               "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "cot": sp.cot, "tg": sp.tan, "cotg": sp.cot,
               "ctg": sp.cot, "e": sp.E})

SUPERSCRIPTS = str.maketrans({"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
                              "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9",
                              "⁻": "-"})

RELS = [("!=", sp.Ne), ("≠", sp.Ne), ("\\ne", sp.Ne), ("<=", sp.Le), (">=", sp.Ge), ("≤", sp.Le), ("≥", sp.Ge),
        ("<", sp.Lt), (">", sp.Gt), ("=", sp.Eq)]


class ParseError(ValueError):
    pass


@dataclass
class Line:
    raw: str
    kind: str
    parts: List[sp.Basic]
    rel: Optional[type] = None
    src: int = -1
    kume: bool = False

    def as_relation(self):
        if self.kind == "bilesik":
            if not self.parts:
                return sp.S.false if self.rel is sp.Or else sp.S.true
            if len(self.parts) == 1:
                return self.parts[0]
            return self.rel(*self.parts, evaluate=False)
        if self.kind != "rel":
            raise ValueError("satır bir bağıntı değil")
        return self.rel(self.parts[0], self.parts[1], evaluate=False)


HEDEF_NOTU = re.compile(r"[,;]?\s*[a-zA-Z]\s*(=\s*\?|kaçtır\s*\??|kaç\s*\??)\s*$")


DOGU_RAKAM = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


ALT_RAKAM = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
TRIG_ADLARI = r"(?:sin|cos|tan|cot|cotg|ctg|tg)"


def _kapanis(s: str, i: int) -> int:
    d = 0
    for j in range(i, len(s)):
        if s[j] == "(":
            d += 1
        elif s[j] == ")":
            d -= 1
            if d == 0:
                return j
    return -1


def _log_donustur(s: str) -> str:
    out, i = [], 0
    while True:
        m = re.compile(r"(?<![A-Za-z])log").search(s, i)
        if not m:
            out.append(s[i:])
            return "".join(out)
        out.append(s[i:m.start()])
        j = m.end()
        taban = "10"
        t = re.compile(r"\s*_?\s*(\d+(?:\.\d+)?|[a-z]|\([^()]*\))").match(s, j)
        ilerisi = s[t.end():].lstrip() if t else ""
        if t and (ilerisi.startswith("(") or re.match(r"[A-Za-z0-9]", ilerisi)) and (t.group(0).lstrip().startswith("_") or t.group(1)[0].isdigit()):
            taban = t.group(1)
            j = t.end()
        k = j
        while k < len(s) and s[k] == " ":
            k += 1
        if k < len(s) and s[k] == "(":
            son = _kapanis(s, k)
            if son < 0:
                out.append(s[m.start():])
                return "".join(out)
            arg, i = s[k + 1:son], son + 1
        else:
            a = re.compile(r"[A-Za-z0-9.]+(?:\^\(?[A-Za-z0-9.]+\)?)?").match(s, k)
            if not a:
                out.append(s[m.start():])
                return "".join(out)
            arg, i = a.group(0), a.end()
        out.append(f"LOG(({arg}), ({taban}))")


def normalize(s: str) -> str:
    s = s.strip()
    s = HEDEF_NOTU.sub("", s).rstrip(" ,;?")
    s = s.replace("**", "^")
    s = s.replace("−", "-").replace("–", "-").replace("·", "*").replace("×", "*")
    s = s.replace("÷", "/").replace("⋅", "*").replace("⇒", "").replace("=>", "")
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("π", "pi")
    s = s.translate(DOGU_RAKAM).replace("٫", ",")
    s = re.sub(r"\|([^|]+)\|", r"abs(\1)", s)
    s = re.sub(r"log\s*([₀₁₂₃₄₅₆₇₈₉]+)", lambda m: "log_" + m.group(1).translate(ALT_RAKAM), s)
    s = re.sub(r"([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: "^(" + m.group(1).translate(SUPERSCRIPTS) + ")", s)
    s = re.sub(r"√\s*\(", "sqrt(", s)
    s = re.sub(r"√\s*([A-Za-z0-9.]+)", r"sqrt(\1)", s)
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    s = re.sub(r"%\s*(\d+(?:\.\d+)?)", r"(\1/100)", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", s)
    s = re.sub(r"(?<!\d)\.|\.(?!\d)|\s\.\s", "*", s)
    s = re.sub(r"\*\s*\*", "*", s)
    s = s.replace(":", "/")
    s = s.replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    s = re.sub(r"(\d+(?:\.\d+)?|[a-z]|\([^()]*\))\s*°", r"der(\1)", s)
    s = re.sub(TRIG_ADLARI + r"\s*\^\s*\(?(\d)\)?\s*(\([^()]*\)|der\([^()]*\)|[A-Za-z0-9]+)",
               lambda m: f"({m.group(0).split('^')[0].strip()}({m.group(2)}))^{m.group(1)}", s)
    s = re.sub(r"(?<![A-Za-z])(" + TRIG_ADLARI[3:-1] + r")\s+(der\([^()]*\)|[A-Za-z0-9.]+)", r"\1(\2)", s)
    s = _log_donustur(s)
    return s.strip()


def parse_expr_tr(s: str) -> sp.Expr:
    s = normalize(s)
    if not s:
        raise ParseError("boş ifade")
    try:
        with sp.evaluate(False):
            e = parse_expr(s, local_dict=LOCALS, transformations=TRANSFORMS, evaluate=False)
    except Exception as exc:
        raise ParseError(f"“{s}” okunamadı. Yazımı kontrol et; çarpma için * ya da yan yana yazım, üs için ^ kullan.") from exc
    e = sp.sympify(e, evaluate=False) if not isinstance(e, sp.Basic) else e
    if not isinstance(e, sp.Expr):
        raise ParseError(f"“{s}” tek bir ifade değil. Virgülle ayrılmış birden fazla şey var.")
    return tidy(e)


def tidy(e: sp.Basic) -> sp.Basic:
    if not e.args or isinstance(e, (sp.Number, sp.Symbol)):
        return e
    args = [tidy(a) for a in e.args]
    if isinstance(e, sp.Mul) and args and args[0] == -1 and len(args) >= 2:
        rest = list(args[1:])
        if len(rest) == 1 and isinstance(rest[0], sp.Mul):
            rest = list(rest[0].args)
        if len(rest) == 1 and rest[0].is_Number and rest[0].is_negative:
            return sp.Mul(sp.Integer(-1), rest[0], evaluate=False)
        if rest[0].is_Number:
            rest[0] = -rest[0]
            return rest[0] if len(rest) == 1 else sp.Mul(*rest, evaluate=False)
        return sp.Mul(sp.Integer(-1), *rest, evaluate=False)
    try:
        return e.func(*args, evaluate=False)
    except TypeError:
        return e.func(*args)


def _split_rel(s: str):
    pieces, ops = [], []
    i, start = 0, 0
    while i < len(s):
        for tok, cls in RELS:
            if s.startswith(tok, i):
                pieces.append(s[start:i])
                ops.append(cls)
                i += len(tok)
                start = i
                break
        else:
            i += 1
    pieces.append(s[start:])
    return pieces, ops


ETIKET = re.compile(r"^\s*(?:\(?[a-hA-H1-9]\)\s+|(?:çözüm|cozum|cevap|yanıt|yanit|solution|answer)\s*:\s*)", re.I)
VEYA = re.compile(r"\s+(?:veya|ya\s+da|yahut|or)\s+|\s*∨\s*", re.I)
VE = re.compile(r"\s+(?:ve|and)\s+|\s*∧\s*", re.I)
KUME_ONEK = re.compile(r"^\s*(?:(?:Ç\s*\.?\s*K\s*\.?|ÇK|Ç|S)\s*=|([a-z])\s*∈)\s*(.*)$")
INDIS = re.compile(r"([a-z])\s*(?:[₁₂₃]|_?[123](?![0-9.]))\s*(?==)")
ISLEC = re.compile(r"<=|>=|!=|[=<>≤≥≠]")


def _derinlik0_bol(s: str, ayiricilar: str) -> List[str]:
    out, d, bas = [], 0, 0
    for i, c in enumerate(s):
        if c in "([{":
            d += 1
        elif c in ")]}":
            d -= 1
        elif c in ayiricilar and d == 0:
            out.append(s[bas:i])
            bas = i + 1
    out.append(s[bas:])
    return out


def _kume_satiri(raw: str) -> Optional[Line]:
    m = KUME_ONEK.match(raw.strip())
    if not m:
        return None
    var = sp.Symbol(m.group(1), real=True) if m.group(1) else SYMBOLS["x"]
    govde = m.group(2).strip().replace("−", "-").replace("–", "-")
    if not govde:
        return None
    if govde in ("∅", "{}", "{ }", "Ø"):
        return Line(raw, "bilesik", [], sp.Or, kume=not m.group(1))
    hepsi = re.match(r"^(?:R|ℝ)\s*(?:(?:-|\\|∖)\s*\{(.*)\})?$", govde)
    if hepsi:
        haric = [parse_expr_tr(t) for t in _derinlik0_bol(hepsi.group(1) or "", ";" if ";" in (hepsi.group(1) or "") else ",") if t.strip()]
        return Line(raw, "bilesik", [sp.Ne(var, h, evaluate=False) for h in haric], sp.And, kume=not m.group(1))
    if govde.startswith("{") and govde.endswith("}"):
        ic = govde[1:-1]
        ogeler = [parse_expr_tr(t) for t in _derinlik0_bol(ic, ";" if ";" in ic else ",") if t.strip()]
        return Line(raw, "bilesik", [sp.Eq(var, o, evaluate=False) for o in ogeler], sp.Or, kume=not m.group(1))
    parcalar = [p.strip() for p in govde.split("∪")]
    araliklar = []
    for p in parcalar:
        a = re.match(r"^([\(\[])\s*(.+?)\s*[,;]\s*(.+?)\s*([\)\]])$", p)
        if not a:
            return None
        sol, sag = a.group(2), a.group(3)
        kosul = []
        if "∞" not in sol:
            kosul.append((sp.Lt if a.group(1) == "(" else sp.Le)(parse_expr_tr(sol), var, evaluate=False))
        if "∞" not in sag:
            kosul.append((sp.Lt if a.group(4) == ")" else sp.Le)(var, parse_expr_tr(sag), evaluate=False))
        araliklar.append(kosul[0] if len(kosul) == 1 else (sp.And(*kosul, evaluate=False) if kosul else sp.S.true))
    if len(araliklar) == 1 and isinstance(araliklar[0], sp.And):
        return Line(raw, "bilesik", list(araliklar[0].args), sp.And, kume=not m.group(1))
    return Line(raw, "bilesik", araliklar, sp.Or, kume=not m.group(1))


def _tek_baginti(parca: str, mode: str, raw: str) -> List[Line]:
    return [ln for ln in _parse_line_tek(parca, mode, raw) if ln.kind in ("rel", "bilesik")]


def _bilesik(parcalar: List[str], baglac, mode: str, raw: str) -> Optional[Line]:
    rels = []
    for p in parcalar:
        try:
            lns = _tek_baginti(p, mode, raw)
        except ParseError:
            return None
        if len(lns) != 1:
            return None
        rels.append(lns[0].as_relation())
    if baglac is None:
        tek = [r for r in rels if isinstance(r, sp.Equality) and r.lhs.is_Symbol and r.lhs not in r.rhs.free_symbols]
        ayni = len(tek) == len(rels) and len({r.lhs for r in tek}) == 1
        baglac = sp.Or if ayni else sp.And
    return Line(raw, "bilesik", rels, baglac)


def parse_line(raw: str, mode: str = "coz") -> List[Line]:
    raw_temiz = ETIKET.sub("", raw).strip()
    k = _kume_satiri(raw_temiz)
    if k is not None:
        return [k]
    parcalar = [p for p in re.split(r"\s*(?:=>|⇒|⟹|→)\s*", raw_temiz) if p.strip()]
    if len(parcalar) > 1:
        return [ln for p in parcalar for ln in _parse_line_tek(p, mode, raw)]
    return _parse_line_tek(raw_temiz, mode, raw)


def _parse_line_tek(parca: str, mode: str, raw: str) -> List[Line]:
    parca = HEDEF_NOTU.sub("", INDIS.sub(r"\1 ", parca.replace("−", "-").replace("–", "-"))).rstrip(" ,;?")
    if mode == "coz" and ISLEC.search(parca):
        for desen, baglac in ((VEYA, sp.Or), (VE, sp.And)):
            ps = [p for p in desen.split(parca) if p.strip()]
            if len(ps) > 1:
                b = _bilesik(ps, baglac, mode, raw)
                if b is not None:
                    return [b]
        ps = [p for p in _derinlik0_bol(parca, ";,") if p.strip()]
        if len(ps) > 1 and all(ISLEC.search(p) for p in ps):
            b = _bilesik(ps, None, mode, raw)
            if b is not None:
                return [b]
        if parca.count("±") == 1:
            b = _bilesik([parca.replace("±", "+"), parca.replace("±", "-")], sp.Or, mode, raw)
            if b is not None:
                return [b]
    s = normalize(parca)
    pieces, ops = _split_rel(s)
    if not ops:
        return [Line(raw, "expr", [parse_expr_tr(s)])]

    out: List[Line] = []
    leading_eq = pieces[0].strip() == ""
    if mode == "sadelestir" or leading_eq:
        if any(op is not sp.Eq for op in ops):
            raise ParseError("sadeleştirme zincirinde eşitsizlik olamaz")
        for k, p in enumerate(pieces):
            if p.strip() == "":
                continue
            kind = "cont" if (k > 0 or leading_eq) else "expr"
            out.append(Line(raw, kind, [parse_expr_tr(p)]))
        return out

    if len(ops) == 2 and all(op in (sp.Lt, sp.Le, sp.Gt, sp.Ge) for op in ops):
        a, m, b = (parse_expr_tr(p) for p in pieces)
        return [Line(raw, "bilesik", [ops[0](a, m, evaluate=False), ops[1](m, b, evaluate=False)], sp.And)]
    lhs, rhs = parse_expr_tr(pieces[0]), parse_expr_tr(pieces[1])
    out.append(Line(raw, "rel", [lhs, rhs], ops[0]))
    return out


def parse_solution(lines: List[str], mode: str = "coz") -> List[Line]:
    out: List[Line] = []
    for k, raw in enumerate(lines):
        if not raw or not raw.strip():
            continue
        for ln in parse_line(raw, mode):
            ln.src = k
            out.append(ln)
    x = SYMBOLS["x"]
    for i, ln in enumerate(out):
        if not ln.kume:
            continue
        onceki = set()
        for o in out[:i]:
            onceki |= (o.as_relation() if o.kind in ("rel", "bilesik") else o.parts[0]).free_symbols
        if len(onceki) == 1 and x not in onceki:
            v = next(iter(onceki))
            ln.parts = [p.xreplace({x: v}) for p in ln.parts]
    return out


def to_latex(obj: Union[sp.Basic, Line]) -> str:
    if isinstance(obj, Line):
        if obj.kind == "rel":
            sym = {sp.Eq: "=", sp.Lt: "<", sp.Gt: ">", sp.Le: r"\le", sp.Ge: r"\ge", sp.Ne: r"\ne"}[obj.rel]
            return f"{to_latex(obj.parts[0])} {sym} {to_latex(obj.parts[1])}"
        prefix = "= " if obj.kind == "cont" else ""
        return prefix + to_latex(obj.parts[0])
    return sp.latex(obj, order="none")
