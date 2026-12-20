from __future__ import annotations

import itertools
import json
import random
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import sympy as sp

from .parse import Line

ESDEGER_ISPAT = "esdeger_ispat"
ESDEGER_OLASILIKSAL = "esdeger_olasiliksal"
YANLIS = "yanlis"
BILINMIYOR = "bilinmiyor"

SAMPLE_LO, SAMPLE_HI = 2, 10**6
S_BOYUT = 2 * (SAMPLE_HI - SAMPLE_LO + 1)
N_SAMPLES = 6
EN_COK_DENEME = 40
PREC = 40
YOKLAMA = [sp.Rational(1, 2), sp.Rational(-3, 2), sp.Rational(2, 3), sp.Rational(-5, 3), sp.Rational(7, 4)]
CELISKI_GUNLUGU = Path(__file__).resolve().parents[2] / "data" / "logs" / "cozucu_celiski.jsonl"
TRIG_ARALIK = sp.Interval(-4 * sp.pi, 4 * sp.pi)


@dataclass
class Verdict:
    hukum: str
    iliski: str = ""
    karsi_ornek: Optional[Dict] = None
    yanilma_ust_siniri: Optional[float] = None
    aciklama: str = ""
    detay: Dict = field(default_factory=dict)

    @property
    def dogru(self) -> bool:
        return self.hukum in (ESDEGER_ISPAT, ESDEGER_OLASILIKSAL)


def _num(e: sp.Expr, subs: Dict) -> Optional[complex]:
    try:
        v = sp.N(e.xreplace(subs), PREC)
    except Exception:
        return None
    if v.has(sp.zoo, sp.nan, sp.oo, -sp.oo) or not v.is_number:
        return None
    try:
        return complex(v)
    except Exception:
        return None


def _gercek(v: Optional[complex]) -> bool:
    return v is not None and abs(v.imag) <= 1e-12 * max(1.0, abs(v.real))


def _rastgele(rnd: random.Random) -> sp.Integer:
    v = rnd.randint(SAMPLE_LO, SAMPLE_HI)
    return sp.Integer(v if rnd.random() < 0.5 else -v)


def _close(a: complex, b: complex) -> bool:
    return abs(a - b) <= 1e-12 * max(1.0, abs(a), abs(b))


def _symbols(*exprs) -> List[sp.Symbol]:
    s = set()
    for e in exprs:
        s |= e.free_symbols
    return sorted(s, key=lambda t: t.name)


def _pay_payda_derece(e: sp.Expr, syms) -> Optional[tuple]:
    p, q = sp.fraction(sp.together(e.doit()))
    if not syms:
        return 0, 0
    if not (p.is_polynomial(*syms) and q.is_polynomial(*syms)):
        return None
    return sp.Poly(sp.expand(p), *syms).total_degree(), sp.Poly(sp.expand(q), *syms).total_degree()


def _degree_bound(a: sp.Expr, b: sp.Expr, syms) -> Optional[int]:
    try:
        da, db = _pay_payda_derece(a, syms), _pay_payda_derece(b, syms)
    except Exception:
        return None
    if da is None or db is None:
        return None
    return max(da[0] + db[1], db[0] + da[1], 1)


def counterexample_expr(a: sp.Expr, b: sp.Expr, rng: int = 3, avoid=()) -> Optional[Dict]:
    syms = _symbols(a, b)
    if not syms:
        va, vb = _num(a, {}), _num(b, {})
        if va is not None and vb is not None and not _close(va, vb):
            return {"degerler": {}, "sol": sp.nsimplify(a.doit()), "sag": sp.nsimplify(b.doit())}
        return None
    vals = [v for v in range(-rng, rng + 1)]
    pts = list(itertools.product(vals, repeat=len(syms)))

    def score(p):
        trivial = sum(1 for v in p if v in (0, 1, -1))
        return (trivial, sum(abs(v) for v in p), [-v for v in p])

    pts.sort(key=score)
    pts = [tuple(sp.Integer(v) for v in p) for p in pts]
    pts += [tuple(YOKLAMA[(i + j) % len(YOKLAMA)] for j in range(len(syms))) for i in range(len(YOKLAMA))]
    avoid = {sp.nsimplify(v) for v in avoid}
    for p in pts:
        if any(v in avoid for v in p):
            continue
        subs = dict(zip(syms, p))
        va, vb = _num(a, subs), _num(b, subs)
        if not (_gercek(va) and _gercek(vb)):
            continue
        if not _close(va, vb):
            sa = sp.nsimplify(sp.simplify(a.xreplace(subs).doit()))
            sb = sp.nsimplify(sp.simplify(b.xreplace(subs).doit()))
            return {"degerler": {str(k): v for k, v in subs.items()}, "sol": sa, "sag": sb}
    return None


def compare_expr(a: sp.Expr, b: sp.Expr, seed: int = 0) -> Verdict:
    syms = _symbols(a, b)
    rnd = random.Random(seed)
    diff = a - b

    def ret():
        return Verdict(YANLIS, "ifade", karsi_ornek=counterexample_expr(a, b),
                       aciklama="İki ifade aynı değeri vermiyor.")

    agree, deneme = 0, 0
    while agree < N_SAMPLES and deneme < EN_COK_DENEME:
        deneme += 1
        subs = {s_: _rastgele(rnd) for s_ in syms}
        va, vb = _num(a, subs), _num(b, subs)
        if not (_gercek(va) and _gercek(vb)):
            continue
        if not _close(va, vb):
            return ret()
        agree += 1
        if not syms:
            agree = N_SAMPLES
    if syms:
        for i in range(len(YOKLAMA)):
            subs = {s_: YOKLAMA[(i + j) % len(YOKLAMA)] for j, s_ in enumerate(syms)}
            va, vb = _num(a, subs), _num(b, subs)
            if _gercek(va) and _gercek(vb) and not _close(va, vb):
                return ret()

    try:
        ev = sp.simplify(sp.expand(diff.doit()))
        if ev == 0:
            return Verdict(ESDEGER_ISPAT, "ifade", aciklama="Fark sembolik olarak sıfır.")
    except Exception:
        pass

    if agree >= N_SAMPLES - 1:
        d = _degree_bound(a, b, syms)
        bound = (d / S_BOYUT) ** agree if d else None
        return Verdict(ESDEGER_OLASILIKSAL, "ifade", yanilma_ust_siniri=bound,
                       aciklama=f"{agree} rastgele noktada tam eşit.")
    return Verdict(BILINMIYOR, "ifade", aciklama="Yeterli değerlendirme noktası bulunamadı.")


_TRIG = (sp.sin, sp.cos, sp.tan, sp.cot)


def _trig_var(e) -> bool:
    return any(isinstance(t, _TRIG) for t in sp.preorder_traversal(e))


def _gercel_kokler(p: sp.Expr, x: sp.Symbol) -> List[sp.Expr]:
    if not p.free_symbols:
        return []
    return sorted(set(sp.Poly(p, x).real_roots()), key=lambda r: float(r))


def rasyonel_kume(rel: sp.Basic, x: sp.Symbol) -> Optional[sp.Set]:
    if not isinstance(rel, sp.core.relational.Relational):
        return None
    paydalar = _paydalar(rel.lhs) + _paydalar(rel.rhs)
    f = (rel.lhs - rel.rhs).doit()
    if f.free_symbols - {x}:
        return None
    if not all(sp.sympify(d).doit().is_polynomial(x) for d in paydalar):
        return None
    N, D = sp.fraction(sp.cancel(sp.together(f)))
    if not (N.is_polynomial(x) and D.is_polynomial(x)):
        return None
    yasak = set()
    for d in paydalar:
        yasak |= set(_gercel_kokler(sp.expand(sp.sympify(d).doit()), x))
    yasak |= set(_gercel_kokler(sp.expand(D), x))
    yasak = sorted(yasak, key=lambda r: float(r))
    tanim = sp.Complement(sp.S.Reals, sp.FiniteSet(*yasak)) if yasak else sp.S.Reals
    N = sp.expand(N)
    op = rel.func
    if N == 0:
        return tanim if op in (sp.Eq, sp.Le, sp.Ge) else sp.S.EmptySet
    kokler = [r for r in _gercel_kokler(N, x) if r not in yasak]
    if op is sp.Eq:
        return sp.FiniteSet(*kokler)
    if op is sp.Ne:
        return sp.Complement(tanim, sp.FiniteSet(*kokler))
    kritik = sorted(set(kokler) | set(yasak), key=lambda r: float(r))
    F = N / D

    def saglar(t) -> bool:
        v = complex(sp.N(F.subs(x, t), 30))
        return {sp.Lt: v.real < 0, sp.Le: v.real <= 0, sp.Gt: v.real > 0, sp.Ge: v.real >= 0}[op]

    parcalar = []
    sinirlar = [-sp.oo] + kritik + [sp.oo]
    for i in range(len(sinirlar) - 1):
        u, v = sinirlar[i], sinirlar[i + 1]
        if u == -sp.oo and v == sp.oo:
            t = sp.Integer(0)
        elif u == -sp.oo:
            t = sp.floor(sp.N(v)) - 1
        elif v == sp.oo:
            t = sp.ceiling(sp.N(u)) + 1
        else:
            t = (u + v) / 2
        if saglar(t):
            parcalar.append(sp.Interval.open(u, v))
    if op in (sp.Le, sp.Ge):
        parcalar += [sp.FiniteSet(r) for r in kokler]
    return sp.Union(*parcalar) if parcalar else sp.S.EmptySet


def _celiski_kaydet(rel, ana, yedek) -> None:
    try:
        CELISKI_GUNLUGU.parent.mkdir(parents=True, exist_ok=True)
        with CELISKI_GUNLUGU.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "baginti": sp.sstr(rel),
                                "yontem": str(ana), "sympy": str(yedek)}, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _solveset(rel, var, domain=sp.S.Reals):
    r = rel.func(rel.lhs.doit(), rel.rhs.doit())
    if isinstance(r, sp.Equality):
        return sp.solveset(sp.Eq(r.lhs - r.rhs, 0), var, domain=domain)
    return sp.solveset(r, var, domain=domain)


def _tanimli(e: sp.Expr, var: sp.Symbol, v) -> bool:
    for n in sp.preorder_traversal(e):
        if isinstance(n, sp.log):
            a = sp.N(n.args[0].subs(var, v))
            if not (a.is_real and a > 0):
                return False
        elif isinstance(n, sp.Pow) and n.exp.is_Rational:
            b = sp.N(n.base.subs(var, v))
            if n.exp.q % 2 == 0 and not (b.is_real and b >= 0):
                return False
            if n.exp < 0 and b == 0:
                return False
    return True


def _aday_kume(rel: sp.Equality, var: sp.Symbol) -> Optional[sp.Set]:
    f = (rel.lhs - rel.rhs).doit()
    try:
        adaylar = sp.solve(f, var)
    except Exception:
        return None
    if not isinstance(adaylar, list):
        return None
    kalan = []
    for a in adaylar:
        a = sp.nsimplify(a) if a.is_number else a
        if not (a.is_number and a.is_real):
            continue
        if not _tanimli(f, var, a):
            continue
        d = sp.N(f.subs(var, a), 30)
        if d.is_real and abs(d) < 1e-20:
            kalan.append(a)
    return sp.FiniteSet(*kalan)


def _solution_set(rel: sp.Basic, var: sp.Symbol, capraz: bool = False):
    if rel is sp.true or rel == sp.S.true:
        return sp.S.Reals
    if rel is sp.false or rel == sp.S.false:
        return sp.S.EmptySet
    if isinstance(rel, sp.Or):
        return sp.Union(*[_solution_set(a, var, capraz) for a in rel.args])
    if isinstance(rel, sp.And):
        return sp.Intersection(*[_solution_set(a, var, capraz) for a in rel.args])
    if _trig_var(rel.lhs) or _trig_var(rel.rhs):
        return _solveset(rel, var, TRIG_ARALIK)
    try:
        ana = rasyonel_kume(rel, var)
    except Exception:
        ana = None
    if ana is None:
        S = _solveset(rel, var)
        if isinstance(S, sp.ConditionSet) and isinstance(rel, sp.Equality):
            S = _aday_kume(rel, var) or S
        return S
    if capraz:
        try:
            yedek = _solveset(rel, var)
            if not isinstance(yedek, sp.ConditionSet) and not _ayni_kume(ana, yedek):
                _celiski_kaydet(rel, ana, yedek)
        except Exception:
            pass
    return ana


def _ayni_kume(s1, s2) -> bool:
    if s1 == s2:
        return True
    try:
        return sp.Complement(s1, s2) is sp.S.EmptySet and sp.Complement(s2, s1) is sp.S.EmptySet
    except Exception:
        return False


def _pick_point(s: sp.Set) -> Optional[sp.Expr]:
    if s is sp.S.EmptySet:
        return None
    if isinstance(s, sp.FiniteSet):
        return sorted(s, key=lambda v: (abs(float(v)), float(v)))[0]
    for cand in [0, 1, -1, 2, -2, 3, -3, 5, -5, 10, -10]:
        if s.contains(cand) == sp.true:
            return sp.Integer(cand)
    try:
        inf, sup = s.inf, s.sup
        if inf.is_finite and sup.is_finite:
            return (inf + sup) / 2
        if inf.is_finite:
            return sp.floor(inf) + 1
        if sup.is_finite:
            return sp.ceiling(sup) - 1
    except Exception:
        pass
    return None


def _holds(rel: sp.Basic, var: sp.Symbol, val) -> Optional[bool]:
    if isinstance(rel, (sp.Or, sp.And)):
        alt = [_holds(a, var, val) for a in rel.args]
        if None in alt:
            return None
        return any(alt) if isinstance(rel, sp.Or) else all(alt)
    if rel in (sp.true, sp.false):
        return bool(rel)
    try:
        r = rel.func(rel.lhs.doit().subs(var, val), rel.rhs.doit().subs(var, val))
        r = sp.simplify(r)
        if r in (sp.true, sp.false):
            return bool(r)
    except Exception:
        pass
    return None


def _serbest(r) -> set:
    try:
        return set(r.free_symbols)
    except AttributeError:
        return set()


def compare_rel(r1: sp.Basic, r2: sp.Basic, capraz: bool = False, haric: sp.Set = sp.S.EmptySet,
                alan: Optional[sp.Set] = None) -> Verdict:
    syms = sorted(_serbest(r1) | _serbest(r2), key=lambda t: t.name)
    if len(syms) != 1:
        if (isinstance(r1, sp.Equality) and isinstance(r2, sp.Equality)):
            f1 = (r1.lhs - r1.rhs).doit()
            f2 = (r2.lhs - r2.rhs).doit()
            q = sp.simplify(f2 / f1)
            if q.is_number and q != 0:
                return Verdict(ESDEGER_ISPAT, "denk", aciklama="Yeni denklem öncekinin sabit katı.")
            return Verdict(BILINMIYOR, "farkli", aciklama="Çok değişkenli; denklik gösterilemedi.")
        return Verdict(BILINMIYOR, "farkli")
    x = syms[0]
    try:
        s1, s2 = _solution_set(r1, x, capraz), _solution_set(r2, x, capraz)
    except Exception as exc:
        return Verdict(BILINMIYOR, "farkli", aciklama=f"Çözüm kümesi hesaplanamadı: {exc}")
    if isinstance(s1, sp.ConditionSet) or isinstance(s2, sp.ConditionSet):
        return Verdict(BILINMIYOR, "farkli", aciklama="Çözüm kümesi kapalı biçimde bulunamadı.")

    trig = any(_trig_var(t) for r in (r1, r2) for t in sp.preorder_traversal(r) if isinstance(t, sp.Expr))
    if alan is not None:
        s1, s2 = sp.Intersection(s1, alan), sp.Intersection(s2, alan)
        if trig and alan.is_subset(TRIG_ARALIK):
            trig = False
    if haric is not sp.S.EmptySet:
        s1, s2 = sp.Complement(s1, haric), sp.Complement(s2, haric)
    det = {"onceki_cozum": s1, "yeni_cozum": s2, "degisken": str(x)}
    if _ayni_kume(s1, s2):
        if trig:
            return Verdict(ESDEGER_OLASILIKSAL, "denk", detay=det,
                           aciklama="Çözüm kümeleri −720° ile 720° arasında aynı.")
        return Verdict(ESDEGER_ISPAT, "denk", aciklama="Çözüm kümesi değişmedi.", detay=det)

    lost = sp.Complement(s1, s2)
    extra = sp.Complement(s2, s1)
    if extra is sp.S.EmptySet:
        iliski, msg = "kok_kaybi", "Bu adımda çözüm kaybedildi."
        p = _pick_point(lost)
    elif lost is sp.S.EmptySet:
        iliski, msg = "yabanci_kok", "Bu adımda olmayan bir çözüm eklendi."
        p = _pick_point(extra)
    else:
        iliski, msg = "farkli", "Bu adımda çözüm kümesi değişti."
        p = _pick_point(lost) if lost is not sp.S.EmptySet else _pick_point(extra)

    ce = None
    if p is not None:
        ce = {"degerler": {str(x): p},
              "onceki_saglar": _holds(r1, x, p), "yeni_saglar": _holds(r2, x, p)}
    return Verdict(YANLIS, iliski, karsi_ornek=ce, aciklama=msg, detay=det)


def sistem_cozumu(sistem: sp.Basic):
    denk = [a for a in (sistem.args if isinstance(sistem, sp.And) else [sistem])]
    if not all(isinstance(d, sp.Equality) for d in denk):
        return None
    fs = [(d.lhs - d.rhs).doit() for d in denk]
    syms = sorted(set().union(*[f.free_symbols for f in fs]), key=lambda t: t.name)
    if all(sp.Poly(f, *syms).total_degree() <= 1 for f in fs):
        cozum = sp.linsolve(fs, *syms)
    else:
        cozum = sp.nonlinsolve(fs, syms)
    if cozum is sp.S.EmptySet:
        return []
    if not isinstance(cozum, sp.FiniteSet):
        return None
    out = []
    for t in cozum:
        if all(v.is_real is not False for v in t):
            out.append(dict(zip(syms, t)))
    return out


def sistemden_cikar_mi(cozumler, satir: sp.Basic) -> Optional[bool]:
    for c in cozumler:
        try:
            r = satir.xreplace(c)
            if isinstance(r, (sp.Or, sp.And)) or r in (sp.true, sp.false):
                v = sp.simplify(r.doit() if hasattr(r, "doit") else r)
            else:
                v = sp.simplify((r.lhs - r.rhs).doit()) == 0 if isinstance(r, sp.Equality) else sp.simplify(r.doit())
            if v in (sp.true, True):
                continue
            if v in (sp.false, False):
                return False
            return None
        except Exception:
            return None
    return True


def _sistem_mi(line: Line) -> bool:
    return line.kind == "bilesik" and line.rel is sp.And and len(line.as_relation().free_symbols) >= 2 \
        and all(isinstance(p, sp.Equality) for p in line.parts)


@dataclass
class Step:
    index: int
    onceki: Line
    yeni: Line
    verdict: Verdict


def _state(line: Line, prev_expr: Optional[sp.Expr] = None):
    if line.kind in ("rel", "bilesik"):
        return ("rel", line.as_relation())
    return ("expr", line.parts[0])


def _sistem_hukmu(cozumler, line: Line) -> Verdict:
    if cozumler is None:
        return Verdict(BILINMIYOR, "sistem", aciklama="Sistem çözülemediği için bu satır denetlenemedi.")
    if not cozumler:
        return Verdict(BILINMIYOR, "sistem", aciklama="Sistemin çözümü yok; satırlar denetlenemedi.")
    v = sistemden_cikar_mi(cozumler, line.as_relation())
    if v is True:
        return Verdict(ESDEGER_ISPAT, "sistemden_cikar", aciklama="Bu satır sistemin bütün çözümlerinde doğru.")
    if v is False:
        return Verdict(YANLIS, "sistem_disi",
                       aciklama="Bu satır sistemden çıkmıyor: sistemin çözümü bu satırı sağlamıyor.")
    return Verdict(BILINMIYOR, "sistem", aciklama="Bu satırın sistemden çıktığı gösterilemedi.")


def _basit_sinir(r) -> bool:
    if not isinstance(r, (sp.Lt, sp.Le, sp.Gt, sp.Ge)):
        return False
    return (r.lhs.is_Symbol and not r.rhs.free_symbols) or (r.rhs.is_Symbol and not r.lhs.free_symbols)


def kosul_alani(line: Line) -> Optional[sp.Set]:
    if line.kind != "bilesik" or line.rel is not sp.And or line.kume:
        return None
    parcalar = [a for p in line.parts for a in (p.args if isinstance(p, sp.And) else [p])]
    sinir = [p for p in parcalar if _basit_sinir(p)]
    ana = [p for p in parcalar if not _basit_sinir(p)]
    if len(ana) != 1 or not sinir:
        return None
    syms = _serbest(line.as_relation())
    if len(syms) != 1:
        return None
    x = next(iter(syms))
    try:
        return sp.Intersection(*[_solution_set(p, x) for p in sinir])
    except Exception:
        return None


def _sayi_kumesi(s) -> Optional[List[sp.Expr]]:
    return list(s) if isinstance(s, sp.FiniteSet) else None


def _mesru_genisleme(r1: sp.Basic, x: sp.Symbol, fazla: List[sp.Expr]) -> Optional[str]:
    if not isinstance(r1, sp.Equality) or not fazla:
        return None
    yasak = set()
    for d in _paydalar(r1.lhs) + _paydalar(r1.rhs):
        try:
            yasak |= set(_gercel_kokler(sp.expand(sp.sympify(d).doit()), x))
        except Exception:
            pass
    L, R = r1.lhs.doit(), r1.rhs.doit()
    neden = None
    for p in fazla:
        if p in yasak:
            neden = neden or "payda"
            continue
        try:
            lp, rp = sp.simplify(L.subs(x, p)), sp.simplify(R.subs(x, p))
        except Exception:
            return None
        if lp.is_real and rp.is_real and sp.simplify(lp + rp) == 0 and lp != 0:
            neden = "kare"
            continue
        return None
    return neden


def _cevap_bicimi(line: Line) -> bool:
    if line.kind == "bilesik" and line.kume:
        return True
    rels = line.parts if line.kind == "bilesik" and line.rel is sp.Or else ([line.as_relation()] if line.kind == "rel" else [])
    return bool(rels) and all(isinstance(r, sp.Equality) and r.lhs.is_Symbol and not r.rhs.free_symbols for r in rels)


def _sayi_metni(v) -> str:
    v = sp.nsimplify(v)
    return sp.sstr(v).replace("-", "−")


def check_solution(lines: List[Line]) -> List[Step]:
    steps: List[Step] = []
    cozumler, sistem_var = None, False
    fazla: List[sp.Expr] = []
    alan = kosul_alani(lines[0]) if lines else None
    for i in range(1, len(lines)):
        a, b = lines[i - 1], lines[i]
        if not sistem_var and _sistem_mi(a):
            sistem_var = True
            try:
                cozumler = sistem_cozumu(a.as_relation())
            except Exception:
                cozumler = None
        ka, va = _state(a)
        kb, vb = _state(b)
        if sistem_var and kb == "rel":
            v = _sistem_hukmu(cozumler, b)
        elif ka == "expr" and kb == "expr":
            v = compare_expr(va, vb, seed=i)
        elif ka == "rel" and kb == "rel":
            haric = sp.FiniteSet(*fazla) if fazla else sp.S.EmptySet
            v = compare_rel(va, vb, capraz=True, haric=haric, alan=alan)
            syms = sorted(_serbest(va) | _serbest(vb), key=str)
            if v.hukum == YANLIS and v.iliski == "yabanci_kok" and len(syms) == 1:
                eklenen = _sayi_kumesi(sp.Complement(v.detay["yeni_cozum"], v.detay["onceki_cozum"]))
                neden = _mesru_genisleme(va, syms[0], eklenen) if eklenen else None
                if neden:
                    fazla += eklenen
                    adlar = ", ".join(f"{syms[0]} = {_sayi_metni(p)}" for p in eklenen)
                    if neden == "kare":
                        notu = (f"İki tarafın karesi alındı; bu adım yeni bir aday ekledi ({adlar}). "
                                "Sonunda bu adayı ilk denklemde denemeyi unutma.")
                    else:
                        notu = (f"{adlar} ilk denklemde paydayı sıfır yapıyor; bu değer çözüm olamaz. "
                                "Sonunda elemeyi unutma.")
                    v = Verdict(ESDEGER_ISPAT, "genisleme", aciklama=notu, detay=dict(v.detay, not_=notu, aday=eklenen))
            if alan is not None and v.dogru and _cevap_bicimi(b) and len(syms) == 1:
                try:
                    yeni = _solution_set(vb, syms[0])
                    disarda = sorted(sp.Complement(yeni, alan), key=lambda t: float(t)) \
                        if isinstance(yeni, sp.FiniteSet) else []
                except Exception:
                    disarda = []
                if disarda:
                    p = disarda[0]
                    v = Verdict(YANLIS, "alan_disi",
                                karsi_ornek={"degerler": {str(syms[0]): p}, "onceki_saglar": False, "yeni_saglar": True},
                                aciklama=f"{syms[0]} = {_sayi_metni(p)} sorudaki koşulu sağlamıyor; cevaba yazılmamalı.",
                                detay={"onceki_cozum": sp.Intersection(yeni, alan), "yeni_cozum": yeni,
                                       "degisken": str(syms[0])})
            if fazla and v.dogru and _cevap_bicimi(b) and len(syms) == 1:
                try:
                    kalan = [p for p in fazla if _holds(vb, syms[0], p)]
                except Exception:
                    kalan = []
                if kalan:
                    p = kalan[0]
                    v = Verdict(YANLIS, "yabanci_kok",
                                karsi_ornek={"degerler": {str(syms[0]): p}, "onceki_saglar": False, "yeni_saglar": True},
                                aciklama=f"{syms[0]} = {_sayi_metni(p)} ilk denklemi sağlamıyor; cevaba yazılmamalı.",
                                detay={"onceki_cozum": sp.EmptySet, "yeni_cozum": sp.FiniteSet(p), "degisken": str(syms[0])})
        elif ka == "rel" and kb == "expr":
            v = Verdict(ESDEGER_OLASILIKSAL, "tekrar", aciklama="Bağıntıdan ifadeye geçiş.")
        else:
            v = Verdict(BILINMIYOR, "gecis", aciklama="İfadeden bağıntıya geçiş.")
        steps.append(Step(i, a, b, v))
    return steps


def _paydalar(e: sp.Expr) -> List[sp.Expr]:
    out = []
    for t in sp.preorder_traversal(e):
        if isinstance(t, sp.Pow) and t.exp.is_number and t.exp.is_negative:
            out.append(t.base)
    return out


def tanim_kaybi(a: sp.Expr, b: sp.Expr) -> List[sp.Expr]:
    syms = _symbols(a, b)
    if len(syms) != 1:
        return []
    x = syms[0]
    try:
        kokler = set()
        for d in _paydalar(a):
            d = sp.sympify(d)
            if d.free_symbols and sp.Poly(d, x).degree() <= 4:
                kokler |= {r for r in sp.solve(sp.Eq(d, 0), x) if r.is_real}
        kayip = []
        for r in sorted(kokler, key=lambda v: float(v)):
            bb = [sp.sympify(d).subs(x, r) for d in _paydalar(b)]
            if all(v != 0 for v in bb):
                kayip.append(r)
        return kayip
    except Exception:
        return []


def first_error(steps: List[Step]) -> Optional[Step]:
    for s in steps:
        if s.verdict.hukum == YANLIS:
            return s
    return None
