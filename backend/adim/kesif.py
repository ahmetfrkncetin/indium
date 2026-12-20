from __future__ import annotations

import itertools
import json
import time
from pathlib import Path
from typing import Dict, List, Optional

import httpx
import sympy as sp

from . import malrules
from .malrules import KUTUPHANE, MalRule, rewrites, same_relation
from .parse import ParseError, parse_expr_tr, parse_line
from .verify import compare_expr, counterexample_expr

KAYIT = Path(__file__).resolve().parents[2] / "data" / "kesif.jsonl"
JOKER = {sp.Symbol(c, real=True) for c in "abcd"}
TAMSAYI = {sp.Symbol(c, real=True) for c in "kmn"}


def _esit(a, b) -> bool:
    if a == b:
        return True
    try:
        return sp.simplify(sp.sympify(str(a)) - sp.sympify(str(b))) == 0
    except Exception:
        return False


def _bagla(p, e, bag):
    if p in bag:
        return bag if _esit(bag[p], e) else None
    if p in TAMSAYI and not (e.is_Integer):
        return None
    if e == 0:
        return None
    return {**bag, p: e}


def eslestir(p, e, bag: Optional[Dict] = None) -> Optional[Dict]:
    bag = {} if bag is None else bag
    if p in JOKER or p in TAMSAYI:
        return _bagla(p, e, bag)
    if p.is_Number:
        return bag if (e.is_Number and e == p) else None
    if isinstance(p, sp.Symbol):
        return bag if e == p else None
    if isinstance(p, sp.Mul) and len(p.args) == 2 and p.args[0] == -1 and e.is_Number and e.is_negative:
        return eslestir(p.args[1], -e, bag)
    if type(p) is not type(e):
        return None
    pa, ea = list(p.args), list(e.args)
    if isinstance(p, (sp.Add, sp.Mul)):
        return _degismeli(p.func, pa, ea, bag)
    if len(pa) != len(ea):
        return None
    for x, y in zip(pa, ea):
        bag = eslestir(x, y, bag)
        if bag is None:
            return None
    return bag


def _degismeli(func, pa, ea, bag):
    if len(ea) < len(pa):
        return None
    if len(ea) > len(pa):
        jokerler = [i for i, x in enumerate(pa) if x in JOKER]
        for j in jokerler:
            digerleri = [x for i, x in enumerate(pa) if i != j]
            for secim in itertools.permutations(range(len(ea)), len(digerleri)):
                bag2 = bag
                for x, i in zip(digerleri, secim):
                    bag2 = eslestir(x, ea[i], bag2)
                    if bag2 is None:
                        break
                if bag2 is None:
                    continue
                kalan = [ea[i] for i in range(len(ea)) if i not in secim]
                bag3 = _bagla(pa[j], func(*kalan, evaluate=False), bag2)
                if bag3 is not None:
                    return bag3
        return None
    for perm in itertools.permutations(ea):
        bag2 = bag
        for x, y in zip(pa, perm):
            bag2 = eslestir(x, y, bag2)
            if bag2 is None:
                break
        if bag2 is not None:
            return bag2
    return None


class KalipHatasi(ValueError):
    pass


def kalip_oku(kalip: str, sonuc: str):
    try:
        if any(op in kalip for op in "=<>≤≥"):
            P = parse_line(kalip, "coz")[0].as_relation()
            R = parse_line(sonuc, "coz")[0].as_relation()
        else:
            P, R = parse_expr_tr(kalip), parse_expr_tr(sonuc)
    except (ParseError, Exception) as exc:
        raise KalipHatasi(f"Kalıp okunamadı: {exc}")
    serbest = (R.free_symbols - P.free_symbols) & (JOKER | TAMSAYI)
    if serbest:
        raise KalipHatasi("Sonuçta kalıpta olmayan harf var: " + ", ".join(map(str, serbest)))
    if not (P.free_symbols & (JOKER | TAMSAYI)):
        raise KalipHatasi("Kalıpta en az bir değişken harf (a, b, c, k, m, n) olmalı.")
    return P, R


def kural_fonksiyonu(P, R):
    def uygula(n):
        try:
            b = eslestir(P, n)
        except Exception:
            return []
        if b is None:
            return []
        try:
            return [R.xreplace(b)]
        except Exception:
            return []
    return uygula


def _uygula_satira(P, R, onceki_satir):
    f = kural_fonksiyonu(P, R)
    if onceki_satir.kind == "bilesik":
        return []
    if isinstance(P, sp.core.relational.Relational):
        if onceki_satir.kind != "rel":
            return []
        return f(onceki_satir.as_relation())
    if onceki_satir.kind == "rel":
        r = onceki_satir.as_relation()
        out = []
        for taraf in (0, 1):
            kok = r.lhs if taraf == 0 else r.rhs
            for alt in rewrites(kok, f, limit=60):
                out.append(r.func(alt, r.rhs, evaluate=False) if taraf == 0 else r.func(r.lhs, alt, evaluate=False))
        return out
    return list(rewrites(onceki_satir.parts[0], f, limit=60))


def dogrula(kalip: str, sonuc: str, onceki: str, yeni: str, mod: str = "coz") -> Dict:
    P, R = kalip_oku(kalip, sonuc)
    o = parse_line(onceki, mod)[-1]
    y = parse_line(yeni, mod)[0]
    rapor: Dict = {"kalip": kalip, "sonuc": sonuc}

    aciklar = False
    for c in _uygula_satira(P, R, o):
        try:
            if y.kind == "rel" and isinstance(c, sp.core.relational.Relational):
                ok = same_relation(c, y.as_relation())
            elif y.kind in ("expr", "cont") and not isinstance(c, sp.core.relational.Relational):
                ok = compare_expr(c, y.parts[0]).dogru
            else:
                ok = False
        except Exception:
            ok = False
        if ok:
            aciklar = True
            break
    rapor["aciklama"] = aciklar

    ornekler = _ornekle(P, R, adet=12)
    yanlis = [o for o in ornekler if o["yanlis"]]
    rapor["yanlis"] = bool(yanlis)
    rapor["karsi_ornek"] = yanlis[0]["metin"] if yanlis else None
    rapor["ornek_sayisi"] = len(ornekler)
    rapor["genellik"] = round(len(yanlis) / len(ornekler), 3) if ornekler else 0.0
    rapor["yeni_davranis"] = round(sum(1 for o in yanlis if o["yeni"]) / len(yanlis), 3) if yanlis else 0.0
    rapor["benzedigi"] = sorted({k for o in yanlis for k in o["ayni_kural"]})
    rapor["gecti"] = bool(aciklar and rapor["yanlis"] and rapor["genellik"] >= 0.5 and rapor["yeni_davranis"] >= 0.5)
    return rapor


DEGERLER = ["x", "2*x", "x + 1", "3", "5", "x**2", "2*x - 1", "7"]


def _ornekle(P, R, adet: int = 12, tohum: int = 0) -> List[Dict]:
    import random
    from .tani import X, _solution_set
    g = random.Random(tohum)
    usler = set()
    for pw in P.atoms(sp.Pow):
        usler |= pw.exp.free_symbols
    jok = sorted((P.free_symbols & JOKER) - usler, key=str)
    tam = sorted((P.free_symbols & TAMSAYI) | (P.free_symbols & JOKER & usler), key=str)
    out = []
    goruldu = set()
    for _ in range(adet * 4):
        secim = g.sample(DEGERLER, len(jok)) if len(jok) <= len(DEGERLER) else [g.choice(DEGERLER) for _ in jok]
        sub = {j: sp.sympify(v, locals={"x": X}) for j, v in zip(jok, secim)}
        sub.update({t: sp.Integer(g.choice([2, 3, 4, 5])) for t in tam})
        anahtar = tuple(sorted((str(k), str(v)) for k, v in sub.items()))
        if anahtar in goruldu:
            continue
        goruldu.add(anahtar)
        try:
            with sp.evaluate(False):
                Pi, Ri = P.xreplace(sub), R.xreplace(sub)
            if isinstance(P, sp.core.relational.Relational):
                s1, s2 = _solution_set(Pi, X), _solution_set(Ri, X)
                yanlis = s1 != s2
                metin = f"{_yaz(Pi)}  ⇒  {_yaz(Ri)}: çözüm {_yaz(s1)} iken {_yaz(s2)} oluyor."
                ayni = [k.id for k in KUTUPHANE if k.seviye == "baginti"
                        and any(_guvenli_kume(c, X) == s2 for c in _guvenli(k.uygula, Pi))]
            else:
                yanlis = not compare_expr(Pi, Ri).dogru
                ce = counterexample_expr(Pi, Ri) if yanlis else None
                metin = f"{_yaz(Pi)} ≠ {_yaz(Ri)}" + (
                    f" (x = {ce['degerler'].get('x', '')} için {ce['sol']} ve {ce['sag']})"
                    if ce and ce.get("degerler") else "")
                ayni = [k.id for k in KUTUPHANE if k.seviye == "ifade"
                        and any(_guvenli_esit(c, Ri) for c in rewrites(Pi, k.uygula, limit=30))]
        except Exception:
            continue
        out.append({"yanlis": bool(yanlis), "yeni": not ayni, "ayni_kural": ayni, "metin": metin})
        if len(out) >= adet:
            break
    return out


def _yaz(e) -> str:
    return str(e).replace("**", "^").replace("*", "·")


def _guvenli(f, n):
    try:
        return f(n)
    except Exception:
        return []


def _guvenli_kume(c, x):
    try:
        from .tani import _solution_set
        return _solution_set(c, x)
    except Exception:
        return None


def _guvenli_esit(a, b) -> bool:
    try:
        return compare_expr(a, b).dogru
    except Exception:
        return False


def _ayni_sinif(mod, a, b) -> bool:
    if mod == "coz":
        return a == b
    try:
        return compare_expr(a, b).dogru
    except Exception:
        return False


ISTEM = """Bir öğrenci matematik çözerken bir satırdan diğerine yanlış geçti.
Öğrencinin kafasındaki YANLIŞ kuralı tahmin et. En fazla 3 farklı öneri ver.
Her kuralı kalıp olarak yaz: "kalip" solda, "sonuc" sağda.
Harfler: a, b, c, d herhangi bir ifade; k, m, n tam sayı. x öğrencinin değişkenidir.
Üs için ^, karekök için sqrt() kullan. Denklem düzeyindeki kural için kalıpta = kullan.
Örnek: kalip "(a+b)^n", sonuc "a^n + b^n", ad "Kuvveti toplamaya dağıtma".
Yalnızca JSON döndür."""

SEMA = {"type": "object", "properties": {"oneriler": {"type": "array", "maxItems": 3, "items": {
    "type": "object", "properties": {"ad": {"type": "string"}, "kalip": {"type": "string"},
                                     "sonuc": {"type": "string"}},
    "required": ["ad", "kalip", "sonuc"]}}}, "required": ["oneriler"]}


def model_onerisi(onceki: str, yeni: str) -> List[Dict]:
    from .reader import LLM_URL
    govde = {
        "messages": [{"role": "system", "content": ISTEM},
                     {"role": "user", "content": f"Önceki satır: {onceki}\nÖğrencinin yazdığı: {yeni}"}],
        "temperature": 0.3, "max_tokens": 400,
        "response_format": {"type": "json_schema", "json_schema": {"name": "kesif", "schema": SEMA}},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    r = httpx.post(f"{LLM_URL}/v1/chat/completions", json=govde, timeout=90)
    r.raise_for_status()
    return json.loads(r.json()["choices"][0]["message"]["content"]).get("oneriler", [])


def kesfet(onceki: str, yeni: str, mod: str = "coz") -> Dict:
    t0 = time.time()
    try:
        oneriler = model_onerisi(onceki, yeni)
    except Exception as exc:
        return {"hata": f"Yerel model öneri üretemedi: {exc}", "oneriler": []}
    sonuc = []
    gorulen = set()
    for o in oneriler:
        anahtar = (o.get("kalip", "").replace(" ", ""), o.get("sonuc", "").replace(" ", ""))
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        try:
            r = dogrula(o["kalip"], o["sonuc"], onceki, yeni, mod)
        except KalipHatasi as exc:
            r = {"kalip": o["kalip"], "sonuc": o["sonuc"], "gecti": False, "okunamadi": str(exc)}
        r["ad"] = o.get("ad", "")
        sonuc.append(r)
        if r.get("gecti"):
            KAYIT.parent.mkdir(parents=True, exist_ok=True)
            with KAYIT.open("a") as f:
                f.write(json.dumps({"zaman": int(time.time()), "onceki": onceki, "yeni": yeni,
                                    "durum": "aday", **{k: v for k, v in r.items() if k != "karsi_ornek"}},
                                   ensure_ascii=False) + "\n")
    return {"oneriler": sonuc, "sure_sn": round(time.time() - t0, 1)}


def adaylar() -> List[Dict]:
    if not KAYIT.exists():
        return []
    return [json.loads(s) for s in KAYIT.read_text().splitlines() if s.strip()]


def karar(sira: int, durum: str) -> Dict:
    if durum not in ("onaylandi", "reddedildi", "aday"):
        raise ValueError("durum")
    kayitlar = adaylar()
    if not 0 <= sira < len(kayitlar):
        raise IndexError(sira)
    kayitlar[sira]["durum"] = durum
    kayitlar[sira]["karar_zamani"] = int(time.time())
    KAYIT.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in kayitlar))
    onayli_kurallari_yukle()
    return kayitlar[sira]


def onayli_kurallari_yukle() -> int:
    malrules.EK.clear()
    for i, k in enumerate(a for a in adaylar() if a.get("durum") == "onaylandi"):
        try:
            P, R = kalip_oku(k["kalip"], k["sonuc"])
        except Exception:
            continue
        baginti = isinstance(P, sp.core.relational.Relational)
        malrules.EK.append(MalRule(
            f"K{i + 1:02d}", k.get("ad") or "Öğretmenin onayladığı kural",
            f"{k['kalip']} → {k['sonuc']}", "—",
            "MAT.9.2.3" if baginti else "MAT.9.1.4", (), "baginti" if baginti else "ifade",
            kural_fonksiyonu(P, R), 0.02))
    return len(malrules.EK)
