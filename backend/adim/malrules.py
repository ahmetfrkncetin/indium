from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional

import sympy as sp

from .parse import Line
from .verify import compare_expr

Node = sp.Basic


@dataclass(frozen=True)
class MalRule:
    id: str
    ad: str
    kalip: str
    dogrusu: str
    kazanim: str
    onkosul: tuple
    seviye: str
    uygula: Callable[[Node], List[Node]]
    on_olasilik: float = 0.05


def _terms(e):
    return list(e.args) if isinstance(e, sp.Add) else [e]


def _is_neg(t):
    if t.is_Number:
        return bool(t.is_negative)
    return isinstance(t, sp.Mul) and t.args and t.args[0].is_number and t.args[0].is_negative


def _abs_term(t):
    if t.is_Number:
        return -t if t.is_negative else t
    if _is_neg(t):
        c = -t.args[0]
        rest = t.args[1:]
        return sp.Mul(c, *rest, evaluate=False) if c != 1 else (sp.Mul(*rest, evaluate=False) if len(rest) > 1 else rest[0])
    return t


def r_kuvvet_dagitma(n):
    if isinstance(n, sp.Pow) and isinstance(n.base, sp.Add) and n.exp.is_Integer and n.exp >= 2:
        k = n.exp
        out = [sp.Add(*[(-1 if _is_neg(t) else 1) * sp.Pow(_abs_term(t), k, evaluate=False)
                        for t in n.base.args], evaluate=False)]
        out.append(sp.Add(*[sp.Pow(t, k, evaluate=False) for t in n.base.args], evaluate=False))
        return out
    return []


def r_kok_dagitma(n):
    if isinstance(n, sp.Pow) and isinstance(n.base, sp.Add) and n.exp == sp.Rational(1, 2):
        return [sp.Add(*[(-1 if _is_neg(t) else 1) * sp.sqrt(_abs_term(t)) for t in n.base.args],
                       evaluate=False)]
    return []


def _pow_parts(f):
    if isinstance(f, sp.Pow):
        return f.base, f.exp
    return f, sp.Integer(1)


def r_us_carpim_carpma(n):
    if not isinstance(n, sp.Mul):
        return []
    fs = list(n.args)
    out = []
    for i in range(len(fs)):
        for j in range(i + 1, len(fs)):
            b1, e1 = _pow_parts(fs[i])
            b2, e2 = _pow_parts(fs[j])
            if b1 == b2 and (e1 != 1 or e2 != 1):
                rest = [f for k, f in enumerate(fs) if k not in (i, j)]
                out.append(sp.Mul(sp.Pow(b1, e1 * e2, evaluate=False), *rest, evaluate=False))
    return out


def r_us_us_toplama(n):
    if isinstance(n, sp.Pow) and isinstance(n.base, sp.Pow):
        return [sp.Pow(n.base.base, n.base.exp + n.exp, evaluate=False)]
    return []


def r_carpim_kuvveti(n):
    if isinstance(n, sp.Pow) and isinstance(n.base, sp.Mul) and n.exp.is_Integer and n.exp >= 2:
        fs = list(n.base.args)
        out = []
        for i in range(len(fs)):
            new = [sp.Pow(f, n.exp, evaluate=False) if k == i else f for k, f in enumerate(fs)]
            out.append(sp.Mul(*new, evaluate=False))
        return out
    return []


def r_negatif_us(n):
    if isinstance(n, sp.Pow) and n.exp.is_Integer and n.exp < 0:
        return [-sp.Pow(n.base, -n.exp, evaluate=False)]
    return []


def r_us_carpma(n):
    if isinstance(n, sp.Pow) and n.exp.is_Integer and n.exp >= 2:
        return [sp.Mul(n.base, n.exp, evaluate=False)]
    return []


def r_sifirinci_kuvvet(n):
    if isinstance(n, sp.Pow) and n.exp == 0:
        return [sp.Integer(0)]
    return []


def r_eksi_parantez(n):
    if isinstance(n, sp.Mul) and len(n.args) == 2 and n.args[0] == -1 and isinstance(n.args[1], sp.Add):
        ts = list(n.args[1].args)
        return [sp.Add(-ts[0], *ts[1:], evaluate=False)]
    if isinstance(n, sp.Mul) and n.args[0].is_number and n.args[0].is_negative and len(n.args) == 2 \
            and isinstance(n.args[1], sp.Add):
        k = n.args[0]
        ts = list(n.args[1].args)
        return [sp.Add(sp.Mul(k, ts[0], evaluate=False), *[sp.Mul(-k, t, evaluate=False) for t in ts[1:]],
                       evaluate=False)]
    return []


def r_dagilma_eksik(n):
    if isinstance(n, sp.Mul) and len(n.args) == 2:
        for k, s in ((n.args[0], n.args[1]), (n.args[1], n.args[0])):
            if isinstance(s, sp.Add) and k != -1:
                ts = list(s.args)
                out = []
                for i in range(len(ts)):
                    new = [sp.Mul(k, t, evaluate=False) if j == i else t for j, t in enumerate(ts)]
                    out.append(sp.Add(*new, evaluate=False))
                return out
    return []


def _frac(n):
    if isinstance(n, sp.Pow) and n.exp == -1:
        return sp.Integer(1), n.base
    if isinstance(n, sp.Mul):
        nums, dens = [], []
        for f in n.args:
            if isinstance(f, sp.Pow) and f.exp == -1:
                dens.append(f.base)
            else:
                nums.append(f)
        if dens:
            num = sp.Mul(*nums, evaluate=False) if len(nums) > 1 else (nums[0] if nums else sp.Integer(1))
            den = sp.Mul(*dens, evaluate=False) if len(dens) > 1 else dens[0]
            return num, den
    if isinstance(n, sp.Rational) and not n.is_Integer:
        return sp.Integer(n.p), sp.Integer(n.q)
    return None


def r_payda_dagitma(n):
    f = _frac(n)
    if f and isinstance(f[1], sp.Add):
        a, den = f
        return [sp.Add(*[sp.Mul(a, sp.Pow(t, -1, evaluate=False), evaluate=False) for t in den.args],
                       evaluate=False)]
    return []


def r_kesir_toplama(n):
    if not isinstance(n, sp.Add):
        return []
    ts = list(n.args)
    out = []
    for i in range(len(ts)):
        for j in range(i + 1, len(ts)):
            f1, f2 = _frac(ts[i]), _frac(ts[j])
            if f1 and f2:
                new = sp.Mul(sp.Add(f1[0], f2[0], evaluate=False),
                             sp.Pow(sp.Add(f1[1], f2[1], evaluate=False), -1, evaluate=False), evaluate=False)
                rest = [t for k, t in enumerate(ts) if k not in (i, j)]
                out.append(sp.Add(new, *rest, evaluate=False))
    return out


def r_yanlis_sadelestirme(n):
    f = _frac(n)
    if not f:
        return []
    num, den = f
    nt, dt = _terms(num), _terms(den)
    out = []
    for t in nt:
        if t in dt:
            rn = [u for u in nt if u != t] or [sp.Integer(1)]
            rd = [u for u in dt if u != t] or [sp.Integer(1)]
            rn_e = sp.Add(*rn, evaluate=False) if len(rn) > 1 else rn[0]
            rd_e = sp.Add(*rd, evaluate=False) if len(rd) > 1 else rd[0]
            out.append(sp.Mul(rn_e, sp.Pow(rd_e, -1, evaluate=False), evaluate=False))
    return out


def r_tamsayi_kesir(n):
    if not isinstance(n, sp.Mul):
        return []
    fs = list(n.args)
    out = []
    for i, k in enumerate(fs):
        if not (k.is_Integer and abs(k) > 1):
            continue
        for j, f in enumerate(fs):
            if j == i or not isinstance(f, (sp.Mul, sp.Pow, sp.Rational)):
                continue
            fr = _frac(f)
            if not fr:
                continue
            a, b = fr
            yeni = sp.Mul(sp.Mul(k, a, evaluate=False), sp.Pow(sp.Mul(k, b, evaluate=False), -1, evaluate=False),
                          evaluate=False)
            rest = [g for m, g in enumerate(fs) if m not in (i, j)]
            out.append(sp.Mul(yeni, *rest, evaluate=False) if rest else yeni)
    return out


def r_kesir_bolme_ters(n):
    if not isinstance(n, sp.Mul):
        return []
    fs = list(n.args)
    out = []
    for i, f in enumerate(fs):
        if not (isinstance(f, sp.Pow) and f.exp == -1):
            continue
        a2 = _frac(f.base)
        rest = fs[:i] + fs[i + 1:]
        if not a2 or not rest:
            continue
        a1 = _frac(sp.Mul(*rest, evaluate=False) if len(rest) > 1 else rest[0])
        if not a1:
            continue
        out.append(sp.Mul(sp.Mul(a1[1], sp.Pow(a1[0], -1, evaluate=False), evaluate=False),
                          sp.Mul(a2[0], sp.Pow(a2[1], -1, evaluate=False), evaluate=False), evaluate=False))
    return out


def r_yuzde_unutma(n):
    if not isinstance(n, sp.Mul):
        return []
    fs = list(n.args)
    for i, f in enumerate(fs):
        if isinstance(f, sp.Pow) and f.exp == -1 and f.base == 100:
            rest = fs[:i] + fs[i + 1:]
            return [sp.Mul(*rest, evaluate=False) if len(rest) > 1 else rest[0]] if rest else []
    return []


def _ondalik(f):
    t = repr(float(f))
    if "e" in t or "." not in t:
        return None
    tam, kesir = t.split(".")
    if kesir == "0":
        return None
    return int(tam + kesir), len(kesir)


def r_ondalik_carpim(n):
    if not isinstance(n, sp.Mul):
        return []
    fl = [f for f in n.args if isinstance(f, sp.Float)]
    if len(fl) < 2:
        return []
    a, b = _ondalik(fl[0]), _ondalik(fl[1])
    if not a or not b:
        return []
    yanlis = sp.Float(a[0] * b[0] / 10 ** max(a[1], b[1]))
    rest = [f for f in n.args if f is not fl[0] and f is not fl[1]]
    return [sp.Mul(yanlis, *rest, evaluate=False) if rest else yanlis]


def r_cift_eksi(n):
    if isinstance(n, sp.Mul) and len(n.args) == 2 and n.args[0] == -1 and n.args[1].is_Number \
            and n.args[1].is_negative:
        return [n.args[1]]
    return []


def _sayisal(e) -> bool:
    return not e.free_symbols


def r_islem_onceligi(n):
    if not isinstance(n, sp.Add) or not _sayisal(n):
        return []
    ts = list(n.args)
    out = []
    for i in range(len(ts) - 1):
        t = ts[i + 1]
        if isinstance(t, sp.Mul) and len(t.args) >= 2:
            ilk, kalan = t.args[0], t.args[1:]
            yeni = sp.Mul(sp.Add(ts[i], ilk, evaluate=False), *kalan, evaluate=False)
            out.append(sp.Add(*(ts[:i] + [yeni] + ts[i + 2:]), evaluate=False) if len(ts) > 2 else yeni)
    return out


def r_benzer_olmayan(n):
    if not isinstance(n, sp.Add):
        return []
    ts = list(n.args)
    out = []
    for i, t in enumerate(ts):
        if not t.is_Number:
            continue
        for j, u in enumerate(ts):
            if j == i or not u.free_symbols:
                continue
            c, r = u.as_coeff_Mul()
            if c.is_Number and r.free_symbols:
                yeni = sp.Mul(sp.Add(t, c, evaluate=False), r, evaluate=False)
                rest = [v for k, v in enumerate(ts) if k not in (i, j)]
                out.append(sp.Add(yeni, *rest, evaluate=False) if rest else yeni)
    return out


def r_eksi_kuvvet(n):
    if isinstance(n, sp.Mul) and len(n.args) == 2 and n.args[0] == -1 and isinstance(n.args[1], sp.Pow) \
            and n.args[1].exp.is_Integer and n.args[1].exp % 2 == 0:
        p = n.args[1]
        return [sp.Pow(sp.Mul(-1, p.base, evaluate=False), p.exp, evaluate=False)]
    return []


def r_kok_kare(n):
    if isinstance(n, sp.Abs) and n.args[0].free_symbols:
        return [n.args[0]]
    if isinstance(n, sp.Pow) and n.exp == sp.Rational(1, 2) and isinstance(n.base, sp.Pow) and n.base.exp == 2 \
            and n.base.base.free_symbols:
        return [n.base.base]
    return []


def _log_parca(n):
    from .parse import Log
    if isinstance(n, Log):
        return n.args[0], n.args[1]
    return None


def r_log_toplam(n):
    from .parse import Log
    lp = _log_parca(n)
    if lp and isinstance(lp[0], sp.Add):
        return [sp.Add(*[Log(t, lp[1]) for t in lp[0].args], evaluate=False)]
    return []


def r_log_carpim(n):
    from .parse import Log
    lp = _log_parca(n)
    if lp and isinstance(lp[0], sp.Mul):
        return [sp.Mul(*[Log(t, lp[1]) for t in lp[0].args], evaluate=False)]
    return []


def r_trig_dagitma(n):
    if isinstance(n, (sp.sin, sp.cos)) and isinstance(n.args[0], sp.Add):
        return [sp.Add(*[n.func(t, evaluate=False) for t in n.args[0].args], evaluate=False)]
    return []


def _rel(func, l, r):
    return func(l, r, evaluate=False)


def b_isaret_degistirmeden_tasima(rel):
    out = []
    for side in (0, 1):
        L, R = (rel.lhs, rel.rhs) if side == 0 else (rel.rhs, rel.lhs)
        ts = _terms(L)
        if len(ts) < 2:
            continue
        for i, t in enumerate(ts):
            rest = [u for k, u in enumerate(ts) if k != i]
            newL = sp.Add(*rest, evaluate=False) if len(rest) > 1 else rest[0]
            newR = sp.Add(R, t, evaluate=False)
            out.append(_rel(rel.func, newL, newR) if side == 0 else _rel(rel.func, newR, newL))
    return out


def _coef_split(e):
    if isinstance(e, sp.Mul) and e.args[0].is_number and e.args[0] not in (1, -1):
        c = e.args[0]
        rest = e.args[1:]
        return c, (sp.Mul(*rest, evaluate=False) if len(rest) > 1 else rest[0])
    return None


def b_katsayi_cikarma(rel):
    cs = _coef_split(rel.lhs)
    if not cs:
        return []
    c, x = cs
    return [_rel(rel.func, x, sp.Add(rel.rhs, -c, evaluate=False))]


def b_katsayi_ters_bolme(rel):
    cs = _coef_split(rel.lhs)
    if not cs:
        return []
    c, x = cs
    return [_rel(rel.func, x, sp.Mul(c, sp.Pow(rel.rhs, -1, evaluate=False), evaluate=False))]


def b_esitsizlik_yon(rel):
    if rel.func is sp.Eq:
        return []
    cs = _coef_split(rel.lhs)
    if not cs or not cs[0].is_negative:
        return []
    c, x = cs
    return [_rel(rel.func, x, sp.Mul(rel.rhs, sp.Pow(c, -1), evaluate=False))]


def b_kare_kok_tek(rel):
    if rel.func is not sp.Eq:
        return []
    L = rel.lhs
    if isinstance(L, sp.Pow) and L.exp == 2:
        return [_rel(sp.Eq, L.base, sp.sqrt(rel.rhs))]
    return []


def b_degiskene_bolme(rel):
    if rel.func is not sp.Eq:
        return []
    out = []
    l, r = rel.lhs.doit(), rel.rhs.doit()
    for s in (l - r).free_symbols:
        if sp.simplify((l - r).subs(s, 0)) == 0:
            nl, nr = sp.cancel(l / s), sp.cancel(r / s)
            out.append(_rel(sp.Eq, nl, nr))
    return out


def b_mutlak_tek(rel):
    if rel.func is not sp.Eq:
        return []
    L = rel.lhs
    if isinstance(L, sp.Abs):
        return [_rel(sp.Eq, L.args[0], rel.rhs)]
    return []


_KATI = {sp.Le: sp.Lt, sp.Lt: sp.Le, sp.Ge: sp.Gt, sp.Gt: sp.Ge}


def b_esitlik_dusurme(rel):
    f = _KATI.get(rel.func)
    return [_rel(f, rel.lhs, rel.rhs)] if f else []


def b_payda_eksik_carpma(rel):
    if not isinstance(rel.lhs, sp.Add):
        return []
    out = []
    for t in rel.lhs.args:
        n, d = sp.fraction(sp.together(t))
        if d.is_Integer and d > 1 and n.free_symbols:
            digerleri = [u for u in rel.lhs.args if u is not t]
            out.append(_rel(rel.func, sp.Add(n, *digerleri, evaluate=False),
                            sp.Mul(d, rel.rhs, evaluate=False)))
    return out


def b_kare_esitsizlik(rel):
    if rel.func is sp.Eq:
        return []
    L = rel.lhs
    if isinstance(L, sp.Pow) and L.exp == 2 and L.base.free_symbols and rel.rhs.is_positive:
        return [_rel(rel.func, L.base, sp.sqrt(rel.rhs))]
    return []


def b_oranti_capraz(rel):
    if rel.func is not sp.Eq:
        return []
    f1, f2 = _frac(rel.lhs), _frac(rel.rhs)
    if not f1 or not f2:
        return []
    return [_rel(sp.Eq, sp.Mul(f1[0], f2[0], evaluate=False), sp.Mul(f1[1], f2[1], evaluate=False))]


def b_trig_tek_cozum(rel):
    if rel.func is not sp.Eq:
        return []
    L, R = rel.lhs, rel.rhs
    ters = {sp.sin: sp.asin, sp.cos: sp.acos}
    if type(L) in ters and not R.free_symbols:
        v = ters[type(L)](R.doit())
        if v.is_real:
            return [_rel(sp.Eq, L.args[0], v)]
    return []


KUTUPHANE: List[MalRule] = [
    MalRule("MR01", "Kuvveti toplamaya dağıtma", "(a+b)^2 = a^2 + b^2", "(a+b)^2 = a^2 + 2ab + b^2",
            "MAT.9.1.4", ("MAT.8.1.1", "MAT.7.2.1"), "ifade", r_kuvvet_dagitma, 0.12),
    MalRule("MR02", "Kökü toplamaya dağıtma", "sqrt(a+b) = sqrt(a) + sqrt(b)", "sqrt(a+b) ≠ sqrt(a) + sqrt(b)",
            "MAT.9.1.1", ("MAT.8.1.2",), "ifade", r_kok_dagitma, 0.08),
    MalRule("MR03", "Tabanları aynı kuvvetlerde üsleri çarpma", "a^m * a^n = a^(m n)", "a^m * a^n = a^(m+n)",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_us_carpim_carpma, 0.08),
    MalRule("MR04", "Kuvvetin kuvvetinde üsleri toplama", "(a^m)^n = a^(m+n)", "(a^m)^n = a^(m n)",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_us_us_toplama, 0.06),
    MalRule("MR05", "Çarpımın kuvvetini tek çarpana uygulama", "(a b)^n = a b^n", "(a b)^n = a^n b^n",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_carpim_kuvveti, 0.06),
    MalRule("MR06", "Negatif üssü negatif sayı sanma", "a^(-n) = -a^n", "a^(-n) = 1/a^n",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_negatif_us, 0.06),
    MalRule("MR07", "Üssü çarpma sanma", "a^n = a n", "2^3 = 2*2*2",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_us_carpma, 0.04),
    MalRule("MR08", "Sıfırıncı kuvveti sıfır sanma", "a^0 = 0", "a^0 = 1",
            "MAT.9.1.1", ("MAT.8.1.1",), "ifade", r_sifirinci_kuvvet, 0.03),
    MalRule("MR09", "Eksiyi parantezin yalnız ilk terimine dağıtma", "-(a+b) = -a + b", "-(a+b) = -a - b",
            "MAT.9.1.4", ("MAT.7.2.1",), "ifade", r_eksi_parantez, 0.10),
    MalRule("MR10", "Çarpımı parantezin yalnız bir terimine dağıtma", "k(a+b) = k a + b", "k(a+b) = k a + k b",
            "MAT.9.1.4", ("MAT.7.2.1",), "ifade", r_dagilma_eksik, 0.08),
    MalRule("MR11", "Paydayı terimlere dağıtma", "a/(b+c) = a/b + a/c", "(a+b)/c = a/c + b/c",
            "MAT.9.1.4", ("MAT.7.1.4",), "ifade", r_payda_dagitma, 0.05),
    MalRule("MR12", "Kesirleri pay ve payda toplayarak toplama", "a/b + c/d = (a+c)/(b+d)", "a/b + c/d = (a d + b c)/(b d)",
            "MAT.9.1.4", ("MAT.7.1.4",), "ifade", r_kesir_toplama, 0.06),
    MalRule("MR13", "Toplamda terim sadeleştirme", "(a+b)/a = b", "(a+b)/a = 1 + b/a",
            "MAT.9.1.4", ("MAT.7.2.1", "MAT.7.1.4"), "ifade", r_yanlis_sadelestirme, 0.07),
    MalRule("MR14", "Terimi karşıya işaret değiştirmeden atma", "a + t = b ⇒ a = b + t", "a + t = b ⇒ a = b - t",
            "MAT.9.2.3", ("MAT.7.2.2",), "baginti", b_isaret_degistirmeden_tasima, 0.12),
    MalRule("MR15", "Katsayıyı bölmek yerine çıkarma", "a x = b ⇒ x = b - a", "a x = b ⇒ x = b/a",
            "MAT.9.2.3", ("MAT.7.2.2",), "baginti", b_katsayi_cikarma, 0.06),
    MalRule("MR16", "Katsayıyı ters bölme", "a x = b ⇒ x = a/b", "a x = b ⇒ x = b/a",
            "MAT.9.2.3", ("MAT.7.2.2", "MAT.7.1.4"), "baginti", b_katsayi_ters_bolme, 0.05),
    MalRule("MR17", "Negatife bölünce eşitsizlik yönünü çevirmeme", "-a x < b ⇒ x < -b/a", "-a x < b ⇒ x > -b/a",
            "MAT.9.2.3", ("MAT.7.2.2",), "baginti", b_esitsizlik_yon, 0.10),
    MalRule("MR18", "Karekök alırken negatif kökü unutma", "x^2 = c ⇒ x = sqrt(c)", "x^2 = c ⇒ x = sqrt(c) , x = -sqrt(c)",
            "MAT.9.1.1", ("MAT.8.1.2",), "baginti", b_kare_kok_tek, 0.10),
    MalRule("MR19", "Değişkene bölerek çözüm kaybetme", "x A = x B ⇒ A = B", "x A = x B ⇒ x(A - B) = 0",
            "MAT.9.2.3", ("MAT.9.1.4",), "baginti", b_degiskene_bolme, 0.06),
    MalRule("MR20", "Mutlak değerde negatif durumu unutma", "|A| = c ⇒ A = c", "|A| = c ⇒ A = c , A = -c",
            "MAT.9.2.3", ("MAT.7.2.2", "MAT.8.1.2"), "baginti", b_mutlak_tek, 0.06),
    MalRule("MR21", "Sınırın dahil olup olmadığını karıştırma", "a ≤ b ⇒ a < b", "a ≤ b ⇒ a ≤ b",
            "MAT.9.2.3", ("MAT.7.2.2",), "baginti", b_esitlik_dusurme, 0.05),
    MalRule("MR22", "Paydayı yok ederken her terimi çarpmama", "x/k + b = c ⇒ x + b = k c", "x/k + b = c ⇒ x + k b = k c",
            "MAT.9.2.3", ("MAT.7.1.4", "MAT.7.2.2"), "baginti", b_payda_eksik_carpma, 0.07),
    MalRule("MR23", "Kareli eşitsizlikte negatif tarafı unutma", "x^2 < c ⇒ x < sqrt(c)", "x^2 < c ⇒ -sqrt(c) < x < sqrt(c)",
            "MAT.9.2.3", ("MAT.8.1.2",), "baginti", b_kare_esitsizlik, 0.05),
    MalRule("MR24", "Tam sayıyla çarparken paydayı da çarpma", "k * a/b = (k a)/(k b)", "k * a/b = (k a)/b",
            "MAT.6.1.7", ("MAT.6.1.6",), "ifade", r_tamsayi_kesir, 0.07),
    MalRule("MR25", "Kesir bölmesinde ilk kesri ters çevirme", "(a/b) / (c/d) = (b/a) * (c/d)", "(a/b) / (c/d) = (a/b) * (d/c)",
            "MAT.6.1.7", ("MAT.6.1.6",), "ifade", r_kesir_bolme_ters, 0.05),
    MalRule("MR26", "Yüzdeyi 100'e bölmeyi unutma", "%p * b = p b", "%p * b = (p/100) b",
            "MAT.6.1.7", ("MAT.6.1.5",), "ifade", r_yuzde_unutma, 0.05),
    MalRule("MR27", "Ondalık çarpımda virgülü yanlış yere koyma", "0,3 * 0,2 = 0,6", "0,3 * 0,2 = 0,06",
            "MAT.6.1.7", ("MAT.6.1.5",), "ifade", r_ondalik_carpim, 0.05),
    MalRule("MR28", "Negatif sayıyı çıkarırken işareti değiştirmeme", "a - (-b) = a - b", "a - (-b) = a + b",
            "MAT.7.1.4", ("MAT.7.1.1",), "ifade", r_cift_eksi, 0.08),
    MalRule("MR29", "İşlem önceliğini atlama", "2 + 3 * 4 = 5 * 4", "2 + 3 * 4 = 2 + 12",
            "MAT.7.1.4", ("MAT.7.1.1",), "ifade", r_islem_onceligi, 0.07),
    MalRule("MR30", "Benzer olmayan terimleri toplama", "a + b x = (a + b) x", "a + b x , toplanamaz",
            "MAT.7.2.1", ("MAT.7.1.4",), "ifade", r_benzer_olmayan, 0.08),
    MalRule("MR31", "Eksiyi kuvvetin içine alma", "-a^2 = (-a)^2", "-a^2 = -(a^2)",
            "MAT.8.1.1", ("MAT.7.1.1",), "ifade", r_eksi_kuvvet, 0.07),
    MalRule("MR32", "Orantıda çapraz çarpımı yanlış kurma", "a/b = c/d ⇒ a c = b d", "a/b = c/d ⇒ a d = b c",
            "MAT.7.1.6", ("MAT.7.1.4",), "baginti", b_oranti_capraz, 0.05),
    MalRule("MR33", "Karekökten mutlak değersiz çıkarma", "sqrt(a^2) = a", "sqrt(a^2) = |a|",
            "MAT.9.1.1", ("MAT.8.1.2",), "ifade", r_kok_kare, 0.06),
    MalRule("MR34", "Logaritmayı toplamaya dağıtma", "log(a+b) = log(a) + log(b)", "log(a b) = log(a) + log(b)",
            "MAT.11.3.5", ("MAT.11.3.4",), "ifade", r_log_toplam, 0.06),
    MalRule("MR35", "Çarpımın logaritmasını çarpım sanma", "log(a b) = log(a) * log(b)", "log(a b) = log(a) + log(b)",
            "MAT.11.3.5", ("MAT.11.3.4",), "ifade", r_log_carpim, 0.05),
    MalRule("MR36", "Sinüs ya da kosinüsü toplamaya dağıtma", "sin(a+b) = sin(a) + sin(b)",
            "sin(a+b) = sin(a) cos(b) + cos(a) sin(b)",
            "MAT.10.1.1", ("MAT.9.1.4",), "ifade", r_trig_dagitma, 0.05),
    MalRule("MR37", "Trigonometrik denklemde ikinci çözümü unutma", "sin(x) = c ⇒ x = arcsin(c)",
            "sin(x) = c ⇒ x = α + k 360° , x = 180° - α + k 360°",
            "MAT.11.3.2", ("MAT.10.1.1",), "baginti", b_trig_tek_cozum, 0.07),
]

KURAL = {r.id: r for r in KUTUPHANE}

EK: List[MalRule] = []


def rewrites(expr: Node, rule: Callable[[Node], List[Node]], limit: int = 200) -> Iterable[Node]:
    count = 0

    bolme_disi = rule is r_negatif_us

    def rec(n, ebeveyn=None):
        nonlocal count
        if not (bolme_disi and isinstance(ebeveyn, sp.Mul) and isinstance(n, sp.Pow) and n.exp == -1):
            for alt in rule(n):
                yield alt
        if not n.args or isinstance(n, (sp.Integer, sp.Rational, sp.Symbol)):
            return
        args = list(n.args)
        for i, a in enumerate(args):
            for alt in rec(a, n):
                new = args[:i] + [alt] + args[i + 1:]
                try:
                    yield n.func(*new, evaluate=False)
                except TypeError:
                    yield n.func(*new)

    for c in rec(expr):
        count += 1
        if count > limit:
            return
        yield c


def _norm_rel(r):
    f = (r.lhs - r.rhs).doit()
    if r.func in (sp.Gt, sp.Ge):
        return -f, (sp.Lt if r.func is sp.Gt else sp.Le)
    return f, r.func


def same_relation(c, s) -> bool:
    f1, op1 = _norm_rel(c)
    f2, op2 = _norm_rel(s)
    if op1 is not op2:
        return False
    oranlar = []
    syms = sorted(f1.free_symbols | f2.free_symbols, key=str)
    for nokta in ((sp.Rational(7, 3), sp.Rational(-5, 2)), (sp.Rational(-11, 4), sp.Rational(13, 5))):
        alt = {v: nokta[i % 2] + i for i, v in enumerate(syms)}
        try:
            a, b = complex(sp.N(f1.xreplace(alt), 20)), complex(sp.N(f2.xreplace(alt), 20))
        except Exception:
            break
        if abs(a) < 1e-12 or abs(b) < 1e-12:
            if (abs(a) < 1e-12) != (abs(b) < 1e-12):
                return False
            continue
        oranlar.append(b / a)
    if len(oranlar) == 2 and abs(oranlar[0] - oranlar[1]) > 1e-9 * max(1.0, abs(oranlar[0])):
        return False
    if f1 == 0 or f2 == 0:
        return sp.simplify(f1 - f2) == 0
    try:
        q = sp.simplify(f2 / f1)
    except Exception:
        return False
    if not q.is_number or q == 0 or q.has(sp.zoo, sp.nan):
        return False
    return op1 is sp.Eq or bool(q > 0)


@dataclass
class Eslesme:
    kural: MalRule
    aday: Node
    ispat: str
    eslik: Optional[MalRule] = None


DERINLIK2_BUTCE = 600
DERINLIK2_SURE = 3.0


def _adaylar(baslangic, kural, rel: bool) -> List[Node]:
    if not rel:
        return list(rewrites(baslangic, kural.uygula, limit=60)) if kural.seviye == "ifade" else []
    if kural.seviye == "baginti":
        try:
            return list(kural.uygula(baslangic))
        except Exception:
            return []
    out = []
    for side in (0, 1):
        base = baslangic.lhs if side == 0 else baslangic.rhs
        for alt in rewrites(base, kural.uygula, limit=60):
            out.append(baslangic.func(alt, baslangic.rhs, evaluate=False) if side == 0
                       else baslangic.func(baslangic.lhs, alt, evaluate=False))
    return out


def _uyar(c, hedef, rel: bool) -> Optional[str]:
    try:
        if rel:
            return "ispat" if same_relation(c, hedef) else None
        v = compare_expr(c, hedef)
        return v.hukum if v.dogru else None
    except Exception:
        return None


def diagnose(onceki: Line, yeni: Line, derinlik: int = 2) -> List[Eslesme]:
    import time
    rel = onceki.kind == "rel" and yeni.kind == "rel"
    if not rel and (onceki.kind in ("rel", "bilesik") or yeni.kind in ("rel", "bilesik")):
        return []
    bas = onceki.as_relation() if rel else onceki.parts[0]
    hedef = yeni.as_relation() if rel else yeni.parts[0]
    kurallar = KUTUPHANE + EK
    found: List[Eslesme] = []
    birinci = []
    for kural in kurallar:
        cs = _adaylar(bas, kural, rel)
        for c in cs:
            h = _uyar(c, hedef, rel)
            if h:
                found.append(Eslesme(kural, c, h))
                break
        birinci.append((kural, cs))
    if found or derinlik < 2:
        found.sort(key=lambda e: -e.kural.on_olasilik)
        return found
    bitis = time.time() + DERINLIK2_SURE
    sayac, gorulen = 0, set()
    ciftler = {}
    def ara():
        nonlocal sayac
        for k1, cs in birinci:
            for c1 in cs:
                for k2 in kurallar:
                    for c2 in _adaylar(c1, k2, rel):
                        anahtar = sp.srepr(c2)
                        if anahtar in gorulen:
                            continue
                        gorulen.add(anahtar)
                        sayac += 1
                        if sayac > DERINLIK2_BUTCE or time.time() > bitis:
                            return
                        h = _uyar(c2, hedef, rel)
                        if h:
                            cift = tuple(sorted((k1.id, k2.id)))
                            if cift not in ciftler:
                                ciftler[cift] = Eslesme(k1, c2, h, eslik=k2)

    ara()
    out = list(ciftler.values())
    out.sort(key=lambda e: -(e.kural.on_olasilik * e.eslik.on_olasilik))
    return out
